from datetime import timezone
from typing import Any, Dict, List

import numpy as np
from sqlalchemy.orm import Session

from app.models import Assessment, LearningSession, Topic


def _ensure_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def analyze_revision_effectiveness(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Revision Effectiveness Intelligence:
    Compares before-revision, immediate after-revision, and delayed assessment scores,
    tracks revision counts & inter-revision intervals, and identifies which revision
    methods produce the strongest measured retention gains for this student.
    """
    topics = db.query(Topic).filter(Topic.user_id == user_id, Topic.is_confirmed.is_(True)).all()

    topic_comparisons: List[Dict[str, Any]] = []
    method_buckets: Dict[str, List[float]] = {}
    all_intervals: List[float] = []

    for t in topics:
        assessments = (
            db.query(Assessment)
            .filter(Assessment.topic_id == t.id, Assessment.user_id == user_id, Assessment.status == "completed", Assessment.score_percent.isnot(None))
            .order_by(Assessment.completed_at.asc())
            .all()
        )
        sessions = (
            db.query(LearningSession)
            .filter(
                LearningSession.topic_id == t.id,
                LearningSession.user_id == user_id,
                LearningSession.session_type.in_(["revision", "practice"]),
                LearningSession.completed.is_(True),
            )
            .order_by(LearningSession.session_date.asc())
            .all()
        )

        if not assessments:
            continue

        # Measure intervals between revisions
        rev_dates = [_ensure_utc(s.session_date) for s in sessions if s.session_date]
        for i in range(1, len(rev_dates)):
            gap = (rev_dates[i] - rev_dates[i - 1]).total_seconds() / 86400.0
            if gap >= 0:
                all_intervals.append(gap)

        # Pair revisions with before/after/delayed assessments
        before_scores = []
        after_scores = []
        delayed_scores = []

        if len(assessments) >= 2:
            before_scores.append(float(assessments[0].score_percent))
            after_scores.append(float(assessments[1].score_percent))
            # Delayed assessment: any completed assessment >= 2 days after the initial/revision point
            anchor_dt = _ensure_utc(assessments[0].completed_at or assessments[0].created_at)
            for a in assessments[1:]:
                a_dt = _ensure_utc(a.completed_at or a.created_at)
                if (a_dt - anchor_dt).total_seconds() / 86400.0 >= 2.0:
                    delayed_scores.append(float(a.score_percent))

        for s in sessions:
            s_dt = _ensure_utc(s.session_date)
            prev_a = [a for a in assessments if _ensure_utc(a.completed_at or a.created_at) <= s_dt]
            next_a = [a for a in assessments if _ensure_utc(a.completed_at or a.created_at) > s_dt]
            if prev_a and next_a:
                gain = float(next_a[0].score_percent) - float(prev_a[-1].score_percent)
                method_buckets.setdefault(s.revision_method or "active_recall", []).append(gain)
                if len(next_a) >= 1:
                    delta_days = (_ensure_utc(next_a[-1].completed_at or next_a[-1].created_at) - s_dt).total_seconds() / 86400.0
                    if delta_days >= 2.0:
                        delayed_scores.append(float(next_a[-1].score_percent))

        # If a topic has assessments + revision sessions without explicit pre/post split, attribute method using latest vs initial
        if not method_buckets and sessions and len(assessments) >= 2:
            gain = float(assessments[-1].score_percent) - float(assessments[0].score_percent)
            for s in sessions:
                method_buckets.setdefault(s.revision_method or "active_recall", []).append(gain)

        before_val = round(float(np.mean(before_scores)), 1) if before_scores else float(assessments[0].score_percent)
        after_val = round(float(np.mean(after_scores)), 1) if after_scores else None
        delayed_val = round(float(np.mean(delayed_scores)), 1) if delayed_scores else None

        topic_comparisons.append({
            "topic_id": t.id,
            "topic_name": t.name,
            "before_revision_score": before_val,
            "after_revision_score": after_val,
            "delayed_assessment_score": delayed_val,
            "net_retention_gain": round((after_val - before_val), 1) if after_val is not None else None,
            "revisions_count": len(sessions),
            "assessments_count": len(assessments),
        })

    method_effectiveness = []
    for method, gains in method_buckets.items():
        method_effectiveness.append({
            "method": method,
            "method_label": method.replace("_", " ").title(),
            "sessions_evaluated": len(gains),
            "avg_score_gain": round(float(np.mean(gains)), 1),
        })
    method_effectiveness.sort(key=lambda x: x["avg_score_gain"], reverse=True)

    best_method = method_effectiveness[0] if method_effectiveness else None
    avg_interval = round(float(np.mean(all_intervals)), 1) if all_intervals else None

    paired = [x for x in topic_comparisons if x["net_retention_gain"] is not None]
    if not paired:
        status = "collecting_learning_data"
        insight = "Collecting revision data — log revisions and complete follow-up assessments to measure effectiveness."
    else:
        avg_gain = round(float(np.mean([x["net_retention_gain"] for x in paired])), 1)
        status = "calibrated"
        insight = (
            f"Across {len(paired)} revised topic(s), average score change is {avg_gain:+.1f}%."
            + (f" Best observed method: {best_method['method_label']} ({best_method['avg_score_gain']:+.1f}% avg change)." if best_method else "")
        )

    return {
        "data_status": status,
        "summary_insight": insight,
        "best_method": best_method,
        "avg_days_between_revisions": avg_interval,
        "topic_comparisons": topic_comparisons,
        "method_effectiveness": method_effectiveness,
    }
