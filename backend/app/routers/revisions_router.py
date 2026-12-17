import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import LearningSession, RevisionSchedule, Subject, Topic, User
from app.schemas import CompleteRevisionRequest
from app.services.prediction_engine import predict_topic_retention
from app.services.revision_planner import refresh_user_revision_schedules, update_adaptive_schedule_for_topic


router = APIRouter(prefix="/api/revisions", tags=["Adaptive Revision Planner"])


def _serialize_schedule(s: RevisionSchedule, db: Session) -> dict:
    topic = db.query(Topic).filter(Topic.id == s.topic_id).first()
    subj = db.query(Subject).filter(Subject.id == topic.subject_id).first() if (topic and topic.subject_id) else None
    try:
        practice = json.loads(s.practice_questions_json or "[]")
    except Exception:
        practice = []
    return {
        "id": s.id,
        "topic_id": s.topic_id,
        "topic_name": topic.name if topic else "Unknown Topic",
        "subject_name": subj.name if subj else "General",
        "subject_color": subj.color if subj else "#6558E8",
        "current_retention": topic.current_retention if topic else None,
        "predicted_future_retention": topic.predicted_future_retention if topic else None,
        "data_status": topic.data_status if topic else "collecting_learning_data",
        "recommended_date": s.recommended_date.isoformat(),
        "priority": s.priority,
        "priority_score": s.priority_score,
        "reason": s.reason,
        "practice_questions": practice,
        "status": s.status,
        "completed_at": s.completed_at.isoformat() if s.completed_at else None,
    }


@router.get("")
def get_revision_planner(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")

    schedules = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.user_id == current_user.id)
        .order_by(RevisionSchedule.priority_score.desc(), RevisionSchedule.recommended_date.asc())
        .all()
    )

    today_revisions = []
    upcoming_revisions = []
    high_priority = []
    completed_revisions = []

    for s in schedules:
        item = _serialize_schedule(s, db)
        rec_dt = s.recommended_date
        if rec_dt.tzinfo is None:
            rec_dt = rec_dt.replace(tzinfo=timezone.utc)
        rec_day = rec_dt.strftime("%Y-%m-%d")

        if s.status == "completed":
            completed_revisions.append(item)
        else:
            if s.priority in ("critical", "high"):
                high_priority.append(item)
            if s.status == "due" or rec_day <= today_str:
                today_revisions.append(item)
            else:
                upcoming_revisions.append(item)

    return {
        "today_revisions": today_revisions,
        "upcoming_revisions": upcoming_revisions,
        "high_priority_topics": high_priority,
        "completed_revisions": completed_revisions,
    }


@router.post("/refresh")
def refresh_revisions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    refresh_user_revision_schedules(db, current_user.id)
    return get_revision_planner(current_user=current_user, db=db)


@router.post("/{schedule_id}/complete")
def complete_revision(
    schedule_id: int,
    payload: CompleteRevisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sched = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.id == schedule_id, RevisionSchedule.user_id == current_user.id)
        .first()
    )
    if not sched:
        raise HTTPException(status_code=404, detail="Revision task not found.")

    now = datetime.now(timezone.utc)
    sched.status = "completed"
    sched.completed_at = now

    topic = db.query(Topic).filter(Topic.id == sched.topic_id, Topic.user_id == current_user.id).first()
    if topic:
        topic.last_revised_at = now
        db.add(LearningSession(
            user_id=current_user.id,
            topic_id=topic.id,
            session_type="revision",
            revision_method=payload.revision_method or "active_recall",
            duration_minutes=payload.duration_minutes,
            notes=payload.notes or "Completed adaptive revision task",
            completed=True,
            session_date=now,
        ))
    db.commit()

    pred = None
    next_sched = None
    if topic:
        pred = predict_topic_retention(db, topic, persist_record=True, now=now)
        next_sched = update_adaptive_schedule_for_topic(db, topic)

    return {
        "completed_schedule_id": sched.id,
        "topic_id": sched.topic_id,
        "updated_prediction": pred,
        "next_schedule": _serialize_schedule(next_sched, db) if next_sched else None,
    }
