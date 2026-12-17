from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    AIRecommendation,
    Assessment,
    LearningSession,
    RetentionRecord,
    RevisionSchedule,
    Subject,
    Topic,
    User,
)
from app.services.prediction_engine import predict_topic_retention


router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")

    topics = (
        db.query(Topic)
        .filter(Topic.user_id == current_user.id, Topic.is_confirmed.is_(True))
        .order_by(Topic.updated_at.desc())
        .all()
    )
    subjects = db.query(Subject).filter(Subject.user_id == current_user.id).all()
    subj_map = {s.id: s for s in subjects}

    calibrated_retentions = []
    topics_at_risk = []
    for t in topics:
        pred = predict_topic_retention(db, t, persist_record=False, now=now)
        ret = pred["estimated_retention"]
        if ret is not None:
            calibrated_retentions.append(ret)
            if ret < 70.0:
                s = subj_map.get(t.subject_id)
                topics_at_risk.append({
                    "id": t.id,
                    "name": t.name,
                    "subject_name": s.name if s else "General",
                    "subject_color": s.color if s else "#6558E8",
                    "current_retention": ret,
                    "predicted_future_score": pred["predicted_future_score"],
                    "forgetting_rate": pred["forgetting_rate"],
                    "uncertainty": pred["uncertainty"],
                })

    topics_at_risk.sort(key=lambda x: x["current_retention"])
    overall_retention = (
        round(sum(calibrated_retentions) / len(calibrated_retentions), 1)
        if calibrated_retentions
        else None
    )

    # Revisions due today
    schedules = (
        db.query(RevisionSchedule)
        .filter(
            RevisionSchedule.user_id == current_user.id,
            RevisionSchedule.status.in_(["due", "upcoming"]),
        )
        .order_by(RevisionSchedule.priority_score.desc())
        .all()
    )
    due_today = []
    for sch in schedules:
        rec_dt = sch.recommended_date
        if rec_dt.tzinfo is None:
            rec_dt = rec_dt.replace(tzinfo=timezone.utc)
        if sch.status == "due" or rec_dt.strftime("%Y-%m-%d") <= today_str:
            t = next((x for x in topics if x.id == sch.topic_id), None)
            due_today.append({
                "id": sch.id,
                "topic_id": sch.topic_id,
                "topic_name": t.name if t else "Topic",
                "priority": sch.priority,
                "reason": sch.reason,
                "recommended_date": sch.recommended_date.isoformat(),
                "current_retention": t.current_retention if t else None,
            })

    # Subject-wise performance
    subject_perf = []
    for s in subjects:
        s_topics = [t for t in topics if t.subject_id == s.id]
        rets = [t.current_retention for t in s_topics if t.current_retention is not None]
        scores = [t.latest_score for t in s_topics if t.latest_score is not None]
        subject_perf.append({
            "subject_id": s.id,
            "subject_name": s.name,
            "color": s.color,
            "topics_count": len(s_topics),
            "avg_retention": round(sum(rets) / len(rets), 1) if rets else None,
            "avg_score": round(sum(scores) / len(scores), 1) if scores else None,
        })

    # Knowledge retention trend over time
    records = (
        db.query(RetentionRecord)
        .filter(RetentionRecord.user_id == current_user.id)
        .order_by(RetentionRecord.recorded_at.asc())
        .all()
    )
    buckets = {}
    for r in records:
        day = r.recorded_at.strftime("%Y-%m-%d")
        buckets.setdefault(day, []).append(r.estimated_retention)
    retention_trend = [
        {"date": d, "retention": round(sum(vals) / len(vals), 1)}
        for d, vals in sorted(buckets.items())
    ]

    # Recent learning activity
    recent_assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == current_user.id, Assessment.status == "completed")
        .order_by(Assessment.completed_at.desc())
        .limit(5)
        .all()
    )
    recent_sessions = (
        db.query(LearningSession)
        .filter(LearningSession.user_id == current_user.id)
        .order_by(LearningSession.session_date.desc())
        .limit(5)
        .all()
    )
    topic_name_map = {t.id: t.name for t in topics}
    activity = []
    for a in recent_assessments:
        activity.append({
            "type": "assessment",
            "title": f"Completed {a.assessment_type.replace('_', ' ')} for {topic_name_map.get(a.topic_id, 'Topic')}",
            "detail": f"Score: {a.score_percent:.0f}% ({a.correct_count}/{a.total_questions})",
            "timestamp": (a.completed_at or a.created_at).isoformat(),
            "topic_id": a.topic_id,
        })
    for sess in recent_sessions:
        activity.append({
            "type": "session",
            "title": f"{sess.session_type.replace('_', ' ').title()}: {topic_name_map.get(sess.topic_id, 'Topic')}",
            "detail": f"{sess.duration_minutes} min session",
            "timestamp": sess.session_date.isoformat(),
            "topic_id": sess.topic_id,
        })
    activity.sort(key=lambda x: x["timestamp"], reverse=True)

    notifications = (
        db.query(AIRecommendation)
        .filter(AIRecommendation.user_id == current_user.id)
        .order_by(AIRecommendation.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "summary": {
            "overall_retention": overall_retention,
            "topics_learned": len(topics),
            "topics_at_risk": len(topics_at_risk),
            "revisions_due_today": len(due_today),
            "data_status": "collecting_learning_data" if not calibrated_retentions else "active",
        },
        "retention_trend": retention_trend,
        "subject_performance": subject_perf,
        "topics_at_risk": topics_at_risk[:6],
        "today_revisions": due_today[:6],
        "recent_activity": activity[:8],
        "notifications": [
            {
                "id": n.id,
                "topic_id": n.topic_id,
                "type": n.recommendation_type,
                "title": n.title,
                "message": n.message,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in notifications
        ],
    }


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(AIRecommendation).filter(AIRecommendation.id == notif_id, AIRecommendation.user_id == current_user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"ok": True}
