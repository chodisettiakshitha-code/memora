import hashlib
import json
import random
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Question, StudyMaterial, Subtopic, Topic


STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "is", "are", "was", "were", "be", "been", "being",
    "that", "this", "these", "those", "it", "its", "as", "into", "about",
    "which", "who", "whom", "whose", "when", "where", "why", "how", "can",
    "could", "should", "would", "will", "may", "might", "must", "has", "have",
    "had", "do", "does", "did", "not", "no", "such", "than", "then", "also",
    "more", "most", "other", "some", "many", "very", "often", "used", "using",
}


def _gather_topic_corpus(db: Session, topic: Topic) -> Tuple[str, str]:
    """Return (primary_text, source_title) strictly from the student's topic and linked study material."""
    parts = []
    source_title = topic.name
    if topic.source_excerpt:
        parts.append(topic.source_excerpt)
    if topic.description and topic.description not in topic.source_excerpt:
        parts.append(topic.description)

    subtopics = db.query(Subtopic).filter(Subtopic.topic_id == topic.id).order_by(Subtopic.order_index).all()
    for st in subtopics:
        if st.content_summary:
            parts.append(f"{st.title}: {st.content_summary}")
        else:
            parts.append(st.title)

    if topic.study_material_id:
        mat = db.query(StudyMaterial).filter(StudyMaterial.id == topic.study_material_id).first()
        if mat:
            source_title = mat.title or mat.file_name
            if len("\n".join(parts)) < 350 and mat.raw_text:
                parts.append(mat.raw_text[:3500])

    corpus = "\n".join(p for p in parts if p).strip()
    if not corpus:
        corpus = f"{topic.name}. {topic.description or ''}".strip()
    return corpus, source_title


def _extract_informative_sentences(text: str) -> List[str]:
    raw_sents = re.split(r"(?<=[.!?])\s+|\n+", text)
    sents = []
    for s in raw_sents:
        cleaned = re.sub(r"\s+", " ", s).strip(" -*•\t")
        if 28 <= len(cleaned) <= 320 and len(cleaned.split()) >= 5:
            sents.append(cleaned)
    return sents


def _extract_key_terms(text: str) -> List[str]:
    words = re.findall(r"\b[A-Za-z][A-Za-z0-9_\-]{3,}\b", text)
    freq: Dict[str, int] = {}
    for w in words:
        lw = w.lower()
        if lw in STOPWORDS:
            continue
        freq[w] = freq.get(w, 0) + 1
    # Boost capitalized/technical terms
    scored = sorted(
        freq.items(),
        key=lambda kv: (kv[1] + (1.5 if kv[0][0].isupper() else 0) + (0.8 if len(kv[0]) >= 7 else 0)),
        reverse=True,
    )
    seen_lower = set()
    terms = []
    for w, _ in scored:
        if w.lower() not in seen_lower:
            seen_lower.add(w.lower())
            terms.append(w)
    return terms[:30]


def _detect_code_content(text: str) -> bool:
    code_markers = [
        "def ", "class ", "function ", "return ", "import ", "const ", "let ",
        "SELECT ", "INSERT ", "for (", "while (", "=>", "()", "{}", "O(n", "O(log",
        "algorithm", "complexity", "recursion", "array", "pointer", "syntax",
    ]
    lower = text.lower()
    return sum(1 for m in code_markers if m.lower() in lower) >= 2


def _try_llm_generate(
    topic_name: str,
    corpus: str,
    source_title: str,
    difficulty: str,
    num_questions: int,
    prior_prompts: List[str],
    include_coding: bool,
) -> Optional[Tuple[List[Dict[str, Any]], str]]:
    """
    Call configured OpenAI or Gemini API if an API key is provided in env.
    Returns (questions_list, provider_mode) or None if unavailable/failed.
    """
    if not settings.has_llm_key:
        return None

    avoid_note = ""
    if prior_prompts:
        avoid_note = "Do NOT repeat or closely paraphrase these previously asked questions:\n" + "\n".join(
            f"- {p[:140]}" for p in prior_prompts[-12:]
        )

    allowed_types = "mcq, true_false, short_answer, conceptual" + (", coding" if include_coding else "")
    prompt = f"""You are an educational assessment generator for MEMORA AI.
Generate exactly {num_questions} grounded assessment questions ONLY from the provided study material for topic "{topic_name}" (source: {source_title}).
Difficulty level: {difficulty}.
Allowed question_type values: {allowed_types}. Include a mix of types.
{avoid_note}

Return STRICT JSON array of objects with keys:
- question_type (one of: {allowed_types})
- difficulty (easy | medium | hard)
- prompt (clear question text)
- options (array of 4 strings for mcq, ["True","False"] for true_false, [] for short_answer/conceptual/coding)
- correct_answer (exact option text for mcq/true_false, or concise model answer for open-ended)
- explanation (why the answer is correct, citing the study material)
- source_reference (short verbatim quote or section from the study material)
- concept_tag (2-4 word concept label)

STUDY MATERIAL:
\"\"\"
{corpus[:6000]}
\"\"\"
"""

    try:
        if settings.OPENAI_API_KEY.strip():
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "messages": [
                            {"role": "system", "content": "Return only valid JSON array."},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.45,
                    },
                )
                resp.raise_for_status()
                raw = resp.json()["choices"][0]["message"]["content"]
                parsed = _extract_json_array(raw)
                if parsed:
                    return parsed[:num_questions], f"openai_{settings.OPENAI_MODEL}"

        if settings.GEMINI_API_KEY.strip():
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY.strip()}"
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.45},
                    },
                )
                resp.raise_for_status()
                raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = _extract_json_array(raw)
                if parsed:
                    return parsed[:num_questions], f"gemini_{settings.GEMINI_MODEL}"
    except Exception:
        return None
    return None


def _extract_json_array(text: str) -> Optional[List[Dict[str, Any]]]:
    match = re.search(r"\[[\s\S]*\]", text)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
        if isinstance(data, list) and all(isinstance(x, dict) and "prompt" in x for x in data):
            return data
    except Exception:
        return None
    return None


def _local_grounded_generate(
    topic: Topic,
    corpus: str,
    source_title: str,
    difficulty: str,
    num_questions: int,
    prior_prompts: List[str],
    variation_nonce: int,
) -> List[Dict[str, Any]]:
    """
    Deterministic + variation-aware NLP question generator strictly grounded in the topic's
    uploaded study material. Rotates sentences, key terms, and question templates across attempts
    so follow-up assessments test the same concepts without repeating identical questions.
    """
    rng = random.Random(f"{topic.id}-{variation_nonce}-{len(prior_prompts)}")
    sentences = _extract_informative_sentences(corpus)
    key_terms = _extract_key_terms(corpus)
    has_code = _detect_code_content(corpus)
    prior_lower = {p.lower().strip() for p in prior_prompts}

    if not sentences:
        sentences = [f"{topic.name} focuses on core principles documented in {source_title}."]

    # Shuffle sentences reproducibly per variation nonce
    indexed_sents = list(enumerate(sentences))
    rng.shuffle(indexed_sents)

    # Question type rotation
    q_types = ["mcq", "true_false", "short_answer", "conceptual"]
    if has_code:
        q_types.append("coding")

    generated: List[Dict[str, Any]] = []
    used_sentences = set()

    def pick_target_term(sent: str) -> Optional[str]:
        sent_words = re.findall(r"\b[A-Za-z][A-Za-z0-9_\-]{3,}\b", sent)
        candidates = [w for w in sent_words if w.lower() not in STOPWORDS and w.lower() not in topic.name.lower()]
        # Prefer terms also in key_terms
        prioritized = [w for w in candidates if any(w.lower() == kt.lower() for kt in key_terms)]
        pool = prioritized or candidates
        if not pool:
            return None
        # Choose longer/more specific term
        pool.sort(key=len, reverse=True)
        return pool[0]

    def build_distractors(correct: str, sent: str) -> List[str]:
        distractors = [
            t for t in key_terms
            if t.lower() != correct.lower() and t.lower() not in sent.lower()
        ]
        rng.shuffle(distractors)
        selected = distractors[:3]
        fallback_pool = [
            "Static Memorization", "Linear Interpolation", "Unbounded Variance",
            "Sequential Buffering", "Passive Indexing", "Deterministic Offset",
        ]
        for fb in fallback_pool:
            if len(selected) >= 3:
                break
            if fb.lower() != correct.lower() and fb not in selected:
                selected.append(fb)
        return selected[:3]

    # Build questions from grounded sentences
    attempt_idx = 0
    while len(generated) < num_questions and attempt_idx < len(indexed_sents) * 3:
        sent_idx, sent = indexed_sents[attempt_idx % len(indexed_sents)]
        attempt_idx += 1

        q_type = q_types[(len(generated) + variation_nonce) % len(q_types)]
        q_diff = difficulty if difficulty != "adaptive" else (["easy", "medium", "hard"][len(generated) % 3])
        term = pick_target_term(sent)

        # Avoid reusing same sentence unless corpus is very short
        if sent_idx in used_sentences and len(used_sentences) < len(indexed_sents):
            continue

        if q_type == "mcq" and term:
            masked = re.sub(rf"\b{re.escape(term)}\b", "______", sent, count=1)
            stem_variants = [
                f"Based on {source_title}, which term accurately completes this statement about {topic.name}?\n\"{masked}\"",
                f"In the study material for {topic.name}, identify the missing concept:\n\"{masked}\"",
            ]
            prompt_text = stem_variants[variation_nonce % len(stem_variants)]
            if prompt_text.lower() in prior_lower:
                prompt_text = stem_variants[(variation_nonce + 1) % len(stem_variants)]

            options = [term] + build_distractors(term, sent)
            rng.shuffle(options)
            generated.append({
                "question_type": "mcq",
                "difficulty": q_diff,
                "prompt": prompt_text,
                "options": options,
                "correct_answer": term,
                "explanation": f"Your study material explicitly states: \"{sent}\"",
                "source_reference": sent,
                "concept_tag": term,
                "variation_seed": f"mcq-{sent_idx}-{variation_nonce}",
            })
            used_sentences.add(sent_idx)

        elif q_type == "true_false":
            make_true = (len(generated) + variation_nonce) % 2 == 0
            if make_true or not term:
                statement = sent
                ans = "True"
                expl = f"True — this is directly supported by your material ({source_title}): \"{sent}\""
            else:
                distractors = build_distractors(term, sent)
                fake_term = distractors[0]
                statement = re.sub(rf"\b{re.escape(term)}\b", fake_term, sent, count=1)
                ans = "False"
                expl = f"False — the study material refers to '{term}', not '{fake_term}'. Original statement: \"{sent}\""

            prompt_text = f"True or False (from {topic.name}): {statement}"
            if prompt_text.lower() in prior_lower:
                prompt_text = f"Verify according to {source_title}: \"{statement}\" — Is this True or False?"

            generated.append({
                "question_type": "true_false",
                "difficulty": q_diff,
                "prompt": prompt_text,
                "options": ["True", "False"],
                "correct_answer": ans,
                "explanation": expl,
                "source_reference": sent,
                "concept_tag": term or topic.name[:40],
                "variation_seed": f"tf-{sent_idx}-{variation_nonce}",
            })
            used_sentences.add(sent_idx)

        elif q_type == "short_answer" and term:
            prompt_variants = [
                f"In {topic.name}, what key term or mechanism is described as follows? \"{re.sub(rf'\\b{re.escape(term)}\\b', '[?]', sent, count=1)}\"",
                f"Name the concept from {source_title} associated with: {sent[:150]} (Hint: starts with '{term[0]}')",
            ]
            prompt_text = prompt_variants[(variation_nonce + len(generated)) % len(prompt_variants)]
            generated.append({
                "question_type": "short_answer",
                "difficulty": q_diff,
                "prompt": prompt_text,
                "options": [],
                "correct_answer": term,
                "explanation": f"Expected answer: '{term}'. Context from study material: \"{sent}\"",
                "source_reference": sent,
                "concept_tag": term,
                "variation_seed": f"sa-{sent_idx}-{variation_nonce}",
            })
            used_sentences.add(sent_idx)

        elif q_type == "coding" and has_code:
            focus = term or topic.name
            prompt_text = (
                f"Coding / Implementation Question ({topic.name}): Write a concise pseudocode or code snippet "
                f"demonstrating how '{focus}' operates based on your notes: \"{sent[:160]}\""
            )
            generated.append({
                "question_type": "coding",
                "difficulty": "hard" if q_diff == "medium" else q_diff,
                "prompt": prompt_text,
                "options": [],
                "correct_answer": f"{focus}: {sent}",
                "explanation": f"A strong implementation should incorporate {focus} and reflect: \"{sent}\"",
                "source_reference": sent,
                "concept_tag": focus,
                "variation_seed": f"code-{sent_idx}-{variation_nonce}",
            })
            used_sentences.add(sent_idx)

        else:
            focus = term or topic.name
            prompt_variants = [
                f"Conceptual Recall ({topic.name}): Explain in your own words the significance of '{focus}' as covered in {source_title}.",
                f"Conceptual Question: How does '{focus}' relate to {topic.name} according to your study material?",
            ]
            prompt_text = prompt_variants[(variation_nonce + len(generated)) % len(prompt_variants)]
            generated.append({
                "question_type": "conceptual",
                "difficulty": q_diff,
                "prompt": prompt_text,
                "options": [],
                "correct_answer": sent,
                "explanation": f"Key explanation from your study notes: \"{sent}\"",
                "source_reference": sent,
                "concept_tag": focus,
                "variation_seed": f"conc-{sent_idx}-{variation_nonce}",
            })
            used_sentences.add(sent_idx)

    return generated[:num_questions]


def generate_questions_for_topic(
    db: Session,
    topic: Topic,
    difficulty: str = "adaptive",
    num_questions: int = 5,
    prior_prompts: Optional[List[str]] = None,
    variation_nonce: int = 0,
) -> Tuple[List[Dict[str, Any]], str]:
    corpus, source_title = _gather_topic_corpus(db, topic)
    prior_prompts = prior_prompts or []
    include_coding = _detect_code_content(corpus)

    llm_res = _try_llm_generate(
        topic_name=topic.name,
        corpus=corpus,
        source_title=source_title,
        difficulty=difficulty,
        num_questions=num_questions,
        prior_prompts=prior_prompts,
        include_coding=include_coding,
    )
    if llm_res:
        questions, mode = llm_res
        for idx, q in enumerate(questions):
            q.setdefault("variation_seed", hashlib.md5(f"{q.get('prompt','')}-{idx}".encode()).hexdigest()[:12])
        return questions, mode

    local_qs = _local_grounded_generate(
        topic=topic,
        corpus=corpus,
        source_title=source_title,
        difficulty=difficulty,
        num_questions=num_questions,
        prior_prompts=prior_prompts,
        variation_nonce=variation_nonce,
    )
    return local_qs, "local_grounded_nlp"


def evaluate_student_answer(question: Question, student_answer: str) -> Tuple[bool, float, str]:
    """
    Evaluate a student's answer against the question's grounded reference answer.
    Returns (is_correct, score_fraction, feedback).
    """
    ans = (student_answer or "").strip()
    expected = (question.correct_answer or "").strip()

    if not ans:
        return False, 0.0, f"No answer submitted. {question.explanation}"

    if question.question_type in ("mcq", "true_false"):
        is_right = ans.lower() == expected.lower()
        if is_right:
            return True, 1.0, f"Correct! {question.explanation}"
        return False, 0.0, f"Incorrect (you answered '{ans}', expected '{expected}'). {question.explanation}"

    if question.question_type == "short_answer":
        ans_l = ans.lower()
        exp_l = expected.lower()
        if exp_l in ans_l or ans_l == exp_l:
            return True, 1.0, f"Correct! Your answer matches '{expected}'. {question.explanation}"
        # Token overlap check for multi-word short answers
        exp_tokens = {w for w in re.findall(r"[a-z0-9]+", exp_l) if w not in STOPWORDS}
        ans_tokens = {w for w in re.findall(r"[a-z0-9]+", ans_l) if w not in STOPWORDS}
        if exp_tokens and len(exp_tokens & ans_tokens) / len(exp_tokens) >= 0.6:
            return True, 1.0, f"Correct! {question.explanation}"
        return False, 0.0, f"Not quite — expected '{expected}'. {question.explanation}"

    # Conceptual or coding question: keyword/concept recall + length rubric
    ref_text = f"{expected} {question.source_reference} {question.concept_tag}".lower()
    ref_keywords = {w for w in re.findall(r"[a-z0-9_]{3,}", ref_text) if w not in STOPWORDS}
    ans_keywords = {w for w in re.findall(r"[a-z0-9_]{3,}", ans.lower()) if w not in STOPWORDS}

    if not ref_keywords:
        is_ok = len(ans.split()) >= 4
        return is_ok, (1.0 if is_ok else 0.0), question.explanation

    overlap = len(ref_keywords & ans_keywords)
    coverage = overlap / min(len(ref_keywords), 8)

    if question.question_type == "coding":
        has_syntax = any(tok in ans for tok in ("(", ")", "{", "}", "=", ":", "def ", "return", "for", "if"))
        score = min(1.0, coverage * 0.75 + (0.35 if has_syntax else 0.0))
    else:
        score = min(1.0, coverage * 1.15)

    if score >= 0.55:
        return True, round(min(1.0, score), 2), f"Good conceptual alignment ({int(min(1.0, score)*100)}% concept coverage). {question.explanation}"
    if score >= 0.30:
        return False, round(score, 2), f"Partially correct ({int(score*100)}% concept coverage), but missing key ideas. {question.explanation}"
    return False, 0.0, f"Needs review — your answer missed core concepts from the material. {question.explanation}"
