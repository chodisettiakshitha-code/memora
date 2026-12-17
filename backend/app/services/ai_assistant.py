import json
import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

from app.config import settings
from app.models import Assessment, ChatMessage, StudyMaterial, Subject, Topic
from app.services.question_generator import generate_questions_for_topic


def _retrieve_relevant_chunks(
    db: Session,
    user_id: int,
    query: str,
    topic_id: Optional[int] = None,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Retrieve the most relevant paragraphs from the student's uploaded study materials
    and confirmed topics using TF-IDF cosine similarity.
    """
    chunks: List[Dict[str, Any]] = []

    if topic_id:
        topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == user_id).first()
        if topic:
            if topic.source_excerpt:
                for para in re.split(r"\n{2,}", topic.source_excerpt):
                    if len(para.strip()) >= 25:
                        chunks.append({
                            "source": f"Topic: {topic.name}",
                            "topic_id": topic.id,
                            "text": para.strip(),
                        })
            if topic.study_material_id:
                mat = db.query(StudyMaterial).filter(StudyMaterial.id == topic.study_material_id, StudyMaterial.user_id == user_id).first()
                if mat and mat.raw_text:
                    for para in re.split(r"\n{2,}", mat.raw_text):
                        if len(para.strip()) >= 30:
                            chunks.append({
                                "source": f"Material: {mat.title}",
                                "topic_id": topic.id,
                                "text": para.strip()[:900],
                            })

    if not chunks:
        materials = db.query(StudyMaterial).filter(StudyMaterial.user_id == user_id).all()
        for mat in materials:
            if mat.raw_text:
                for para in re.split(r"\n{2,}", mat.raw_text):
                    if len(para.strip()) >= 30:
                        chunks.append({
                            "source": f"Material: {mat.title}",
                            "topic_id": None,
                            "text": para.strip()[:900],
                        })
        topics = db.query(Topic).filter(Topic.user_id == user_id).all()
        for t in topics:
            if t.source_excerpt or t.description:
                chunks.append({
                    "source": f"Topic: {t.name}",
                    "topic_id": t.id,
                    "text": (t.source_excerpt or t.description)[:900],
                })

    if not chunks:
        return []

    texts = [c["text"] for c in chunks]
    try:
        if HAS_SKLEARN:
            vec = TfidfVectorizer(stop_words="english", max_features=2000)
            tfidf = vec.fit_transform(texts + [query])
            sims = cosine_similarity(tfidf[-1], tfidf[:-1]).flatten()
        else:
            def _tokens(t: str) -> List[str]:
                return [w for w in re.findall(r"[a-z0-9]{3,}", t.lower())]
            docs_tok = [_tokens(t) for t in texts]
            q_tok = _tokens(query)
            n_docs = len(docs_tok)
            df: Counter = Counter()
            for dt in docs_tok:
                df.update(set(dt))
            q_tf = Counter(q_tok)
            sims_list = []
            for dt in docs_tok:
                d_tf = Counter(dt)
                vocab = set(q_tf.keys()) | set(d_tf.keys())
                dot = sum(
                    (q_tf[w] * math.log((n_docs + 1) / (df[w] + 1))) *
                    (d_tf[w] * math.log((n_docs + 1) / (df[w] + 1)))
                    for w in vocab
                )
                qn = math.sqrt(sum((q_tf[w] * math.log((n_docs + 1) / (df[w] + 1))) ** 2 for w in q_tf))
                dn = math.sqrt(sum((d_tf[w] * math.log((n_docs + 1) / (df[w] + 1))) ** 2 for w in d_tf))
                sims_list.append(dot / (qn * dn) if qn > 0 and dn > 0 else 0.0)
            import numpy as np
            sims = np.array(sims_list, dtype=float)

        ranked_indices = sims.argsort()[::-1][:top_k]
        results = []
        for idx in ranked_indices:
            results.append({
                **chunks[idx],
                "score": round(float(sims[idx]), 3),
            })
        return results
    except Exception:
        return [{**c, "score": 0.1} for c in chunks[:top_k]]


def _call_llm_grounded(query: str, chunks: List[Dict[str, Any]], student_context: str) -> Optional[str]:
    if not settings.has_llm_key:
        return None
    context_block = "\n\n".join(f"[{c['source']}]\n{c['text']}" for c in chunks) if chunks else "No uploaded study material chunks matched."
    system_prompt = (
        "You are MEMORA AI's Study Assistant. Answer strictly grounded in the student's uploaded study materials provided below. "
        "Always cite which material/topic supports your answer. If the uploaded materials do not cover part of the question, "
        "you MUST clearly separate any supplementary explanation under a heading 'Additional Explanation (Beyond Uploaded Material)' "
        "and never pretend it came from their notes."
    )
    user_prompt = f"Student Learning Context:\n{student_context}\n\nRetrieved Study Material:\n{context_block}\n\nStudent Request:\n{query}"

    try:
        if settings.OPENAI_API_KEY.strip():
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.3,
                    },
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]

        if settings.GEMINI_API_KEY.strip():
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY.strip()}"
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    url,
                    json={"contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}]},
                )
                resp.raise_for_status()
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None
    return None


def answer_student_query(
    db: Session,
    user_id: int,
    message: str,
    topic_id: Optional[int] = None,
    action: str = "chat",
) -> Dict[str, Any]:
    topics = db.query(Topic).filter(Topic.user_id == user_id, Topic.is_confirmed.is_(True)).all()
    selected_topic = next((t for t in topics if t.id == topic_id), None) if topic_id else None

    # Save user message
    db.add(ChatMessage(user_id=user_id, topic_id=topic_id, role="user", content=message))
    db.commit()

    chunks = _retrieve_relevant_chunks(db, user_id, message, topic_id=topic_id, top_k=4)
    citations = [{"source": c["source"], "excerpt": c["text"][:220], "score": c["score"]} for c in chunks if c["score"] > 0.02]

    # Build student context summary
    weak_topics = sorted(
        [t for t in topics if t.current_retention is not None],
        key=lambda t: t.current_retention or 100.0,
    )[:4]
    student_ctx = (
        f"Confirmed topics: {len(topics)}. "
        f"Lowest retention topics: " + ", ".join(f"{t.name} ({t.current_retention:.0f}%)" for t in weak_topics)
    )

    is_external = False
    mode_used = "local_document_grounded"

    # Special structured actions backed by real student data & materials
    if action == "weak_topics":
        if not topics:
            reply = "You haven't confirmed any studied topics yet. Upload study material or add a topic to begin tracking retention."
        elif not weak_topics:
            reply = "You have topics registered, but no baseline assessments completed yet. Complete an assessment so MEMORA AI can identify which topics need attention."
        else:
            lines = ["### Topics Requiring Attention (Based on Your Retention Model)\n"]
            for t in weak_topics:
                subj = db.query(Subject).filter(Subject.id == t.subject_id).first()
                subj_name = subj.name if subj else "General"
                lines.append(
                    f"- **{t.name}** ({subj_name}) — Estimated retention: **{t.current_retention:.0f}%**, "
                    f"Latest score: **{t.latest_score or 0:.0f}%**, Forgetting rate: `{t.forgetting_rate or 0:.2f}/day`."
                )
            lines.append("\n**Recommendation:** Start with the lowest-retention topic above using a short active-recall revision.")
            reply = "\n".join(lines)

    elif action == "revision_reason" and selected_topic:
        ret_str = f"{selected_topic.current_retention:.0f}%" if selected_topic.current_retention is not None else "uncalibrated (collecting data)"
        fut_str = f"{selected_topic.predicted_future_retention:.0f}%" if selected_topic.predicted_future_retention is not None else "pending baseline"
        reply = (
            f"### Why **{selected_topic.name}** Needs Revision\n\n"
            f"- **Current Estimated Retention:** {ret_str}\n"
            f"- **5-Day Predicted Score (without revision):** {fut_str}\n"
            f"- **Latest Assessment Score:** {selected_topic.latest_score if selected_topic.latest_score is not None else 'Not assessed yet'}%\n"
            f"- **Forgetting Rate:** {selected_topic.forgetting_rate or 'Baseline prior'}/day\n\n"
            f"Revising this topic resets the decay curve and boosts your memory stability parameter."
        )

    elif action == "flashcards" and (selected_topic or chunks):
        target = selected_topic or (topics[0] if topics else None)
        if target:
            qs, _ = generate_questions_for_topic(db, target, difficulty="medium", num_questions=4, variation_nonce=7)
            cards = ["### Study Flashcards (Grounded in Your Material)\n"]
            for idx, q in enumerate(qs, 1):
                cards.append(f"**Card {idx} — {q['concept_tag']}**\n- **Front:** {q['prompt']}\n- **Back:** {q['correct_answer']} — _{q['source_reference'][:160]}_\n")
            reply = "\n".join(cards)
        else:
            reply = "Please select a topic or upload study material first so I can generate flashcards from your notes."

    elif action == "practice_questions" and (selected_topic or topics):
        target = selected_topic or topics[0]
        qs, gen_mode = generate_questions_for_topic(db, target, difficulty="adaptive", num_questions=3, variation_nonce=19)
        mode_used = gen_mode
        lines = [f"### Practice Questions for **{target.name}**\n"]
        for idx, q in enumerate(qs, 1):
            lines.append(f"{idx}. **[{q['question_type'].upper()}]** {q['prompt']}")
            if q["options"]:
                lines.append("   Options: " + " | ".join(q["options"]))
            lines.append(f"   *Answer:* ||{q['correct_answer']}|| — {q['explanation']}\n")
        reply = "\n".join(lines)

    elif action == "summarize" and (selected_topic or chunks):
        target_chunks = chunks if chunks else []
        if selected_topic and selected_topic.source_excerpt:
            summary_sents = re.split(r"(?<=[.!?])\s+", selected_topic.source_excerpt)[:5]
            reply = (
                f"### Summary of **{selected_topic.name}** (From Your Study Material)\n\n"
                + "\n".join(f"- {s.strip()}" for s in summary_sents if s.strip())
            )
        elif target_chunks:
            reply = "### Summary From Your Uploaded Materials\n\n" + "\n\n".join(
                f"**{c['source']}**: {c['text'][:320]}..." for c in target_chunks[:3]
            )
        else:
            reply = "No study material text is attached to this topic yet."

    else:
        # Try LLM first if API key exists, otherwise transparent grounded synthesis
        llm_answer = _call_llm_grounded(message, chunks, student_ctx)
        if llm_answer:
            reply = llm_answer
            mode_used = "llm_grounded"
        elif citations:
            best = chunks[0]
            supporting = [c for c in chunks if c["score"] > 0.02][:3]
            lines = ["### Answer Grounded in Your Study Materials\n"]
            for c in supporting:
                sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", c["text"]) if len(s.strip()) > 20]
                excerpt = " ".join(sents[:3]) if sents else c["text"][:360]
                lines.append(f"**From {c['source']}:**\n> {excerpt}\n")
            if selected_topic and selected_topic.current_retention is not None:
                lines.append(
                    f"\n**Your Retention Context:** Currently at **{selected_topic.current_retention:.0f}%** retention for *{selected_topic.name}*."
                )
            lines.append(
                "\n*Note: Answered directly from your uploaded materials using local document retrieval (no external LLM API key configured).*"
            )
            reply = "\n".join(lines)
        else:
            is_external = True
            reply = (
                "### No Matching Passage Found in Your Uploaded Study Materials\n\n"
                "I searched your uploaded documents and confirmed topics, and could not find a passage directly answering that question. "
                "To keep answers strictly grounded and avoid fabricating facts from your syllabus:\n\n"
                "- Try selecting a specific topic above or uploading the relevant chapter notes.\n"
                "- You can also ask me to **Identify weak topics**, **Generate flashcards**, or **Summarize** one of your saved topics."
            )

    assistant_msg = ChatMessage(
        user_id=user_id,
        topic_id=topic_id,
        role="assistant",
        content=reply,
        citations_json=json.dumps(citations),
        is_external_explanation=is_external,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "id": assistant_msg.id,
        "role": "assistant",
        "content": reply,
        "citations": citations,
        "is_external_explanation": is_external,
        "mode_used": mode_used,
        "created_at": assistant_msg.created_at.isoformat(),
    }
