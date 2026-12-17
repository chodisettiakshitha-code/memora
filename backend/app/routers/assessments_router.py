import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Assessment, Question, StudentAnswer, Subject, Topic, User
from app.schemas import GenerateAssessmentRequest, SubmitAssessmentRequest
from app.services.experiment_service import record_experiment_observation_if_enrolled
from app.services.prediction_engine import predict_topic_retention
from app.services.question_generator import evaluate_student_answer, generate_questions_for_topic
from app.services.revision_planner import update_adaptive_schedule_for_topic


router = APIRouter(prefix="/api/assessments", tags=["Assessments"])


@router.get("")
def list_assessments(
    topic_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Assessment).filter(Assessment.user_id == current_user.id)
    if topic_id:
        q = q.filter(Assessment.topic_id == topic_id)
    items = q.order_by(Assessment.created_at.desc()).all()

    results = []
    for a in items:
        topic = db.query(Topic).filter(Topic.id == a.topic_id).first()
        subj = db.query(Subject).filter(Subject.id == topic.subject_id).first() if (topic and topic.subject_id) else None
        results.append({
            "id": a.id,
            "topic_id": a.topic_id,
            "topic_name": topic.name if topic else "Unknown Topic",
            "subject_name": subj.name if subj else "General",
            "assessment_type": a.assessment_type,
            "difficulty": a.difficulty,
            "generation_mode": a.generation_mode,
            "total_questions": a.total_questions,
            "correct_count": a.correct_count,
            "score_percent": a.score_percent,
            "avg_response_time_sec": a.avg_response_time_sec,
            "status": a.status,
            "created_at": a.created_at.isoformat(),
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        })
    return results


@router.post("/generate")
def generate_assessment(
    payload: GenerateAssessmentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(Topic.id == payload.topic_id, Topic.user_id == current_user.id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")

    # Gather prior prompts to avoid repeating identical questions
    prior_questions = (
        db.query(Question)
        .filter(Question.topic_id == topic.id)
        .order_by(Question.id.desc())
        .limit(20)
        .all()
    )
    prior_prompts = [q.prompt for q in prior_questions]
    prior_count = db.query(Assessment).filter(Assessment.topic_id == topic.id, Assessment.user_id == current_user.id).count()

    # Determine assessment type automatically if first assessment
    assess_type = payload.assessment_type
    if prior_count == 0 and assess_type == "adaptive_followup":
        assess_type = "baseline"

    difficulty = payload.difficulty
    if difficulty == "adaptive":
        if topic.latest_score is None:
            difficulty = "medium"
        elif topic.latest_score >= 85:
            difficulty = "hard"
        elif topic.latest_score < 60:
            difficulty = "easy"
        else:
            difficulty = "medium"

    gen_questions, mode = generate_questions_for_topic(
        db=db,
        topic=topic,
        difficulty=difficulty,
        num_questions=payload.num_questions,
        prior_prompts=prior_prompts,
        variation_nonce=prior_count + 1,
    )

    assessment = Assessment(
        user_id=current_user.id,
        topic_id=topic.id,
        assessment_type=assess_type,
        difficulty=difficulty,
        generation_mode=mode,
        total_questions=len(gen_questions),
        status="in_progress",
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)

    created_qs = []
    for idx, qd in enumerate(gen_questions):
        q_row = Question(
            assessment_id=assessment.id,
            topic_id=topic.id,
            question_type=qd["question_type"],
            difficulty=qd.get("difficulty", difficulty),
            prompt=qd["prompt"],
            options_json=json.dumps(qd.get("options", [])),
            correct_answer=qd["correct_answer"],
            explanation=qd.get("explanation", ""),
            source_reference=qd.get("source_reference", ""),
            concept_tag=qd.get("concept_tag", topic.name[:40]),
            variation_seed=qd.get("variation_seed", f"v{prior_count}-{idx}"),
            order_index=idx,
        )
        db.add(q_row)
        db.commit()
        db.refresh(q_row)
        created_qs.append({
            "id": q_row.id,
            "question_type": q_row.question_type,
            "difficulty": q_row.difficulty,
            "prompt": q_row.prompt,
            "options": qd.get("options", []),
            "concept_tag": q_row.concept_tag,
            "order_index": idx,
        })

    return {
        "assessment": {
            "id": assessment.id,
            "topic_id": topic.id,
            "topic_name": topic.name,
            "assessment_type": assessment.assessment_type,
            "difficulty": assessment.difficulty,
            "generation_mode": assessment.generation_mode,
            "total_questions": assessment.total_questions,
            "status": assessment.status,
            "created_at": assessment.created_at.isoformat(),
        },
        "questions": created_qs,
    }


@router.get("/{assessment_id}")
def get_assessment_details(
    assessment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessment = (
        db.query(Assessment)
        .filter(Assessment.id == assessment_id, Assessment.user_id == current_user.id)
        .first()
    )
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    topic = db.query(Topic).filter(Topic.id == assessment.topic_id).first()
    questions = db.query(Question).filter(Question.assessment_id == assessment.id).order_by(Question.order_index).all()
    answers_by_qid = {
        ans.question_id: ans
        for ans in db.query(StudentAnswer).filter(StudentAnswer.assessment_id == assessment.id).all()
    }

    q_list = []
    for q in questions:
        opts = []
        try:
            opts = json.loads(q.options_json or "[]")
        except Exception:
            opts = []
        ans = answers_by_qid.get(q.id)
        item = {
            "id": q.id,
            "question_type": q.question_type,
            "difficulty": q.difficulty,
            "prompt": q.prompt,
            "options": opts,
            "concept_tag": q.concept_tag,
        }
        if assessment.status == "completed" or ans:
            item.update({
                "correct_answer": q.correct_answer,
                "explanation": q.explanation,
                "source_reference": q.source_reference,
                "student_answer": ans.student_answer if ans else None,
                "is_correct": ans.is_correct if ans else None,
                "score_fraction": ans.score_fraction if ans else None,
                "feedback": ans.feedback if ans else None,
                "response_time_sec": ans.response_time_sec if ans else None,
            })
        q_list.append(item)

    return {
        "assessment": {
            "id": assessment.id,
            "topic_id": assessment.topic_id,
            "topic_name": topic.name if topic else "Topic",
            "assessment_type": assessment.assessment_type,
            "difficulty": assessment.difficulty,
            "generation_mode": assessment.generation_mode,
            "total_questions": assessment.total_questions,
            "correct_count": assessment.correct_count,
            "score_percent": assessment.score_percent,
            "avg_response_time_sec": assessment.avg_response_time_sec,
            "status": assessment.status,
            "created_at": assessment.created_at.isoformat(),
            "completed_at": assessment.completed_at.isoformat() if assessment.completed_at else None,
        },
        "questions": q_list,
    }


@router.post("/{assessment_id}/submit")
def submit_assessment(
    assessment_id: int,
    payload: SubmitAssessmentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessment = (
        db.query(Assessment)
        .filter(Assessment.id == assessment_id, Assessment.user_id == current_user.id)
        .first()
    )
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    if assessment.status == "completed":
        raise HTTPException(status_code=400, detail="Assessment has already been submitted.")

    questions = db.query(Question).filter(Question.assessment_id == assessment.id).all()
    q_map = {q.id: q for q in questions}
    ans_map = {a.question_id: a for a in payload.answers}

    now = datetime.now(timezone.utc)
    total_score = 0.0
    correct_count = 0
    response_times = []
    evaluated_results = []

    for q in questions:
        sub = ans_map.get(q.id)
        student_ans = sub.student_answer if sub else ""
        rt = float(sub.response_time_sec) if sub else 20.0
        response_times.append(rt)

        is_ok, score_frac, feedback = evaluate_student_answer(q, student_ans)
        if is_ok:
            correct_count += 1
        total_score += score_frac

        db.add(StudentAnswer(
            assessment_id=assessment.id,
            question_id=q.id,
            user_id=current_user.id,
            student_answer=student_ans,
            is_correct=is_ok,
            score_fraction=score_frac,
            feedback=feedback,
            response_time_sec=rt,
            answered_at=now,
        ))
        evaluated_results.append({
            "question_id": q.id,
            "prompt": q.prompt,
            "question_type": q.question_type,
            "student_answer": student_ans,
            "correct_answer": q.correct_answer,
            "is_correct": is_ok,
            "score_fraction": score_frac,
            "feedback": feedback,
            "explanation": q.explanation,
            "source_reference": q.source_reference,
        })

    total_q = max(len(questions), 1)
    score_pct = round((total_score / total_q) * 100.0, 1)
    avg_rt = round(sum(response_times) / max(len(response_times), 1), 1)

    assessment.correct_count = correct_count
    assessment.score_percent = score_pct
    assessment.avg_response_time_sec = avg_rt
    assessment.status = "completed"
    assessment.completed_at = now

    topic = db.query(Topic).filter(Topic.id == assessment.topic_id).first()
    if topic:
        if topic.initial_score is None:
            topic.initial_score = score_pct
        topic.latest_score = score_pct
        if assessment.assessment_type in ("revision_check", "adaptive_followup"):
            topic.last_revised_at = now
    db.commit()

    prediction = None
    updated_schedule = None
    if topic:
        prediction = predict_topic_retention(db, topic, persist_record=True, now=now)
        updated_schedule = update_adaptive_schedule_for_topic(db, topic)
        record_experiment_observation_if_enrolled(db, current_user.id, topic, score_pct)

    return {
        "assessment_id": assessment.id,
        "score_percent": score_pct,
        "correct_count": correct_count,
        "total_questions": len(questions),
        "avg_response_time_sec": avg_rt,
        "results": evaluated_results,
        "updated_prediction": prediction,
        "updated_schedule": {
            "id": updated_schedule.id,
            "recommended_date": updated_schedule.recommended_date.isoformat(),
            "priority": updated_schedule.priority,
            "reason": updated_schedule.reason,
        } if updated_schedule else None,
    }
