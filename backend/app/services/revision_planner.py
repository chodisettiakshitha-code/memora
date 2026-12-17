import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models import AIRecommendation, RevisionSchedule, Topic
from app.services.prediction_engine import predict_topic_retention
from app.services.question_generator import generate_questions_for_topic


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def update_adaptive_schedule_for_topic(db: Session, topic: Topic) -> RevisionSchedule:
    """
    Compute or update the active revision recommendation for a topic based on:
    - current retention estimate
    - forgetting rate
    - predicted future assessment score
    - revision & assessment history
    """
    now = datetime.now(timezone.utc)
    pred = predict_topic_retention(db, topic, persist_record=False, now=now)

    retention = pred["estimated_retention"]
    forgetting_rate = pred["forgetting_rate"] or 0.15
    future_score = pred["predicted_future_score"]

    # Determine adaptive spacing & priority
    if retention is None:
        # Topic has no baseline assessment yet
        days_until = 0
        priority = "high"
        priority_score = 78.0
        reason = (
            "No baseline assessment recorded yet. Complete a quick baseline check so "
            "MEMORA AI can calibrate your personal forgetting curve."
        )
    else:
        # Days until retention drops below target threshold (70%)
        target_retention = 72.0
        if retention <= 55.0:
            days_until = 0
            priority = "critical"
            priority_score = min(99.0, 95.0 - retention * 0.25 + forgetting_rate * 25.0)
            reason = (
                f"Estimated retention has fallen to {retention:.0f}% (forgetting rate {forgetting_rate:.2f}/day). "
                f"Immediate spaced recall is recommended to prevent steep decay."
            )
        elif retention <= 72.0 or (future_score is not None and future_score <= 62.0):
            days_until = 0 if retention <= 66.0 else 1
            priority = "high"
            priority_score = min(90.0, 82.0 - retention * 0.15 + forgetting_rate * 20.0)
            reason = (
                f"Current retention is {retention:.0f}%, and 5-day predicted performance is "
                f"{future_score:.0f}%. Revising now strengthens long-term stability."
            )
        elif retention <= 84.0:
            # Compute optimal spaced day from stability
            stability = pred.get("stability_days", 7.0)
            days_until = max(2, min(7, round(stability * 0.45)))
            priority = "medium"
            priority_score = 55.0
            reason = (
                f"Healthy retention ({retention:.0f}%). Scheduled at your optimal spaced-repetition "
                f"interval (+{days_until} days) before decay accelerates."
            )
        else:
            stability = pred.get("stability_days", 12.0)
            days_until = max(5, min(14, round(stability * 0.6)))
            priority = "low"
            priority_score = 30.0
            reason = (
                f"Strong mastery ({retention:.0f}% retention). Maintenance review scheduled in "
                f"{days_until} days to lock in long-term recall."
            )

    recommended_dt = now + timedelta(days=days_until)
    status = "due" if days_until == 0 else "upcoming"

    # Generate 2 quick practice prompts grounded in the topic
    qs, _ = generate_questions_for_topic(db, topic, difficulty="adaptive", num_questions=2, variation_nonce=int(now.timestamp()) % 100)
    practice_preview = [
        {"prompt": q["prompt"], "question_type": q["question_type"], "correct_answer": q["correct_answer"], "explanation": q["explanation"]}
        for q in qs
    ]

    # Update existing pending/due schedule for this topic if one exists, otherwise create
    existing = (
        db.query(RevisionSchedule)
        .filter(
            RevisionSchedule.topic_id == topic.id,
            RevisionSchedule.user_id == topic.user_id,
            RevisionSchedule.status.in_(["due", "upcoming"]),
        )
        .order_by(RevisionSchedule.created_at.desc())
        .first()
    )

    if existing:
        existing.recommended_date = recommended_dt
        existing.priority = priority
        existing.priority_score = round(priority_score, 1)
        existing.reason = reason
        existing.status = status
        existing.practice_questions_json = json.dumps(practice_preview)
        schedule = existing
    else:
        schedule = RevisionSchedule(
            user_id=topic.user_id,
            topic_id=topic.id,
            recommended_date=recommended_dt,
            priority=priority,
            priority_score=round(priority_score, 1),
            reason=reason,
            practice_questions_json=json.dumps(practice_preview),
            status=status,
        )
        db.add(schedule)

    # Create a notification recommendation if critical or high
    if priority in ("critical", "high"):
        recent_alert = (
            db.query(AIRecommendation)
            .filter(
                AIRecommendation.user_id == topic.user_id,
                AIRecommendation.topic_id == topic.id,
                AIRecommendation.is_read.is_(False),
            )
            .first()
        )
        if not recent_alert:
            db.add(AIRecommendation(
                user_id=topic.user_id,
                topic_id=topic.id,
                recommendation_type="decay_warning" if priority == "critical" else "revision_alert",
                title=f"{'Urgent' if priority == 'critical' else 'Recommended'} revision: {topic.name}",
                message=reason,
                metadata_json=json.dumps({"priority": priority, "retention": retention}),
            ))

    db.commit()
    db.refresh(schedule)
    return schedule


def refresh_user_revision_schedules(db: Session, user_id: int) -> List[RevisionSchedule]:
    topics = db.query(Topic).filter(Topic.user_id == user_id, Topic.is_confirmed.is_(True)).all()
    schedules = []
    for topic in topics:
        schedules.append(update_adaptive_schedule_for_topic(db, topic))
    return schedules
