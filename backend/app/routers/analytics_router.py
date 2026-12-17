from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Assessment, LearningSession, RetentionRecord, RevisionSchedule, Subject, Topic, User
from app.services.prediction_engine import predict_topic_retention


router = APIRouter(prefix="/api/analytics", tags=["Knowledge Analytics"])


@router.get("")
def get_analytics(
    subject_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=max(1, min(days, 365)))

    topic_q = db.query(Topic).filter(Topic.user_id == current_user.id, Topic.is_confirmed.is_(True))
    if subject_id:
        topic_q = topic_q.filter(Topic.subject_id == subject_id)
    if topic_id:
        topic_q = topic_q.filter(Topic.id == topic_id)
    topics = topic_q.all()

    # Refresh current retention snapshots in memory (without bloating DB records)
    topic_preds = []
    for t in topics:
        pred = predict_topic_retention(db, t, persist_record=False, now=now)
        subj = db.query(Subject).filter(Subject.id == t.subject_id).first() if t.subject_id else None
        topic_preds.append({
            "topic_id": t.id,
            "topic_name": t.name,
            "subject_id": t.subject_id,
            "subject_name": subj.name if subj else "General",
            "subject_color": subj.color if subj else "#6558E8",
            "initial_score": t.initial_score,
            "latest_score": t.latest_score,
            "estimated_retention": pred["estimated_retention"],
            "predicted_future_score": pred["predicted_future_score"],
            "confidence": pred["confidence"],
            "uncertainty": pred["uncertainty"],
            "bkt_mastery": pred["bkt_mastery"],
            "forgetting_rate": pred["forgetting_rate"],
            "data_status": pred["data_status"],
            "learning_date": t.learning_date.isoformat(),
        })

    calibrated = [tp for tp in topic_preds if tp["estimated_retention"] is not None]
    overall_retention = (
        round(sum(tp["estimated_retention"] for tp in calibrated) / len(calibrated), 1)
        if calibrated
        else None
    )

    # Subject-wise retention
    subjects = db.query(Subject).filter(Subject.user_id == current_user.id).all()
    subject_breakdown = []
    for s in subjects:
        s_topics = [tp for tp in calibrated if tp["subject_id"] == s.id]
        all_s_topics = [tp for tp in topic_preds if tp["subject_id"] == s.id]
        avg_ret = round(sum(x["estimated_retention"] for x in s_topics) / len(s_topics), 1) if s_topics else None
        avg_score = round(sum(x["latest_score"] for x in s_topics if x["latest_score"] is not None) / max(len([x for x in s_topics if x["latest_score"] is not None]), 1), 1) if s_topics else None
        subject_breakdown.append({
            "subject_id": s.id,
            "subject_name": s.name,
            "color": s.color,
            "topic_count": len(all_s_topics),
            "calibrated_count": len(s_topics),
            "avg_retention": avg_ret,
            "avg_latest_score": avg_score,
        })

    # Knowledge decay trends from RetentionRecord history
    rec_q = db.query(RetentionRecord).filter(
        RetentionRecord.user_id == current_user.id,
        RetentionRecord.recorded_at >= cutoff,
    )
    if topic_id:
        rec_q = rec_q.filter(RetentionRecord.topic_id == topic_id)
    elif subject_id:
        t_ids = [t.id for t in topics]
        rec_q = rec_q.filter(RetentionRecord.topic_id.in_(t_ids)) if t_ids else rec_q.filter(RetentionRecord.id == -1)

    records = rec_q.order_by(RetentionRecord.recorded_at.asc()).all()
    daily_buckets = {}
    for r in records:
        day_key = r.recorded_at.strftime("%Y-%m-%d")
        daily_buckets.setdefault(day_key, []).append(r)

    decay_trends = [
        {
            "date": day,
            "avg_retention": round(sum(x.estimated_retention for x in recs) / len(recs), 1),
            "avg_predicted_score": round(sum(x.predicted_next_score for x in recs) / len(recs), 1),
            "observations": len(recs),
        }
        for day, recs in sorted(daily_buckets.items())
    ]

    # Assessment performance history
    assess_q = db.query(Assessment).filter(
        Assessment.user_id == current_user.id,
        Assessment.status == "completed",
        Assessment.completed_at >= cutoff,
    )
    if topic_id:
        assess_q = assess_q.filter(Assessment.topic_id == topic_id)
    elif subject_id:
        t_ids = [t.id for t in topics]
        assess_q = assess_q.filter(Assessment.topic_id.in_(t_ids)) if t_ids else assess_q.filter(Assessment.id == -1)

    assessments = assess_q.order_by(Assessment.completed_at.asc()).all()
    assessment_history = []
    for a in assessments:
        t = next((x for x in topics if x.id == a.topic_id), None)
        assessment_history.append({
            "id": a.id,
            "date": (a.completed_at or a.created_at).strftime("%Y-%m-%d"),
            "topic_name": t.name if t else "Topic",
            "assessment_type": a.assessment_type,
            "score_percent": a.score_percent,
            "avg_response_time_sec": a.avg_response_time_sec,
        })

    # Strong & weak topics
    sorted_by_ret = sorted(calibrated, key=lambda x: x["estimated_retention"])
    weak_topics = sorted_by_ret[:5]
    strong_topics = list(reversed(sorted_by_ret[-5:]))

    # Revision effectiveness: compare initial_score vs latest_score on revised topics
    revision_effectiveness = []
    for t in topics:
        rev_cnt = (
            db.query(RevisionSchedule)
            .filter(RevisionSchedule.topic_id == t.id, RevisionSchedule.status == "completed")
            .count()
        )
        sess_cnt = (
            db.query(LearningSession)
            .filter(LearningSession.topic_id == t.id, LearningSession.session_type == "revision")
            .count()
        )
        if t.initial_score is not None and t.latest_score is not None:
            revision_effectiveness.append({
                "topic_name": t.name,
                "initial_score": t.initial_score,
                "latest_score": t.latest_score,
                "delta": round(t.latest_score - t.initial_score, 1),
                "revisions_completed": max(rev_cnt, sess_cnt),
                "current_retention": t.current_retention,
            })

    # Retention heatmap matrix (topic x last 7 days projected/actual)
    heatmap = []
    for t in topics[:12]:
        pred = predict_topic_retention(db, t, persist_record=False, now=now)
        curve = pred.get("future_curve", [])
        heatmap.append({
            "topic_id": t.id,
            "topic_name": t.name,
            "data_status": pred["data_status"],
            "cells": [
                {"label": f"D+{c['day_offset']}", "value": c["predicted_retention"]}
                for c in curve
            ],
        })

    return {
        "overall_retention": overall_retention,
        "total_topics": len(topics),
        "calibrated_topics": len(calibrated),
        "data_status": "collecting_learning_data" if not calibrated else ("hybrid_adaptive" if len(assessments) < 8 else "personalized_ml"),
        "subject_breakdown": subject_breakdown,
        "topic_retention": topic_preds,
        "decay_trends": decay_trends,
        "assessment_history": assessment_history,
        "strong_topics": strong_topics,
        "weak_topics": weak_topics,
        "revision_effectiveness": revision_effectiveness,
        "retention_heatmap": heatmap,
    }
