from datetime import datetime, timezone
from typing import Any, Dict, List

import numpy as np
from sqlalchemy.orm import Session

from app.models import Assessment, LearningSession, RevisionSchedule, Subject, Topic
from app.services.prediction_engine import predict_topic_retention


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_topic_forgetting_risk(
    db: Session,
    topic: Topic,
    now: datetime | None = None,
) -> Dict[str, Any]:
    """
    Separate Forgetting-Risk Prediction & Explainable AI (XAI) Engine.
    Classifies topics into: Low Risk, Moderate Risk, High Risk, Critical Risk
    (or Insufficient Data when unassessed) while clearly separating measured
    performance from model-predicted forgetting risk.
    """
    now = now or datetime.now(timezone.utc)
    subj = db.query(Subject).filter(Subject.id == topic.subject_id).first() if topic.subject_id else None

    assessments = (
        db.query(Assessment)
        .filter(Assessment.topic_id == topic.id, Assessment.user_id == topic.user_id, Assessment.status == "completed")
        .order_by(Assessment.completed_at.asc())
        .all()
    )
    revisions_done = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.topic_id == topic.id, RevisionSchedule.user_id == topic.user_id, RevisionSchedule.status == "completed")
        .count()
    )
    sessions_done = (
        db.query(LearningSession)
        .filter(
            LearningSession.topic_id == topic.id,
            LearningSession.user_id == topic.user_id,
            LearningSession.session_type.in_(["revision", "practice"]),
            LearningSession.completed.is_(True),
        )
        .count()
    )
    revision_count = max(revisions_done, sessions_done)

    pred = predict_topic_retention(db, topic, persist_record=False, now=now)

    # Insufficient data state
    if not assessments or pred["estimated_retention"] is None:
        days_since = max((now - (_ensure_utc(topic.learning_date) or now)).total_seconds() / 86400.0, 0.0)
        return {
            "topic_id": topic.id,
            "topic_name": topic.name,
            "subject_name": subj.name if subj else "General",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "measured_performance": None,
            "predicted_retention": None,
            "predicted_future_score": None,
            "model_confidence": pred["confidence"],
            "uncertainty_band": pred["uncertainty"],
            "data_status": "collecting_learning_data",
            "explainable_ai": {
                "why_at_risk": "Collecting learning data — no completed baseline assessment exists yet for this topic.",
                "influencing_data": [
                    {"factor": "Days since topic studied", "value": f"{days_since:.1f} days", "impact": "neutral"},
                    {"factor": "Completed assessments", "value": "0", "impact": "missing_baseline"},
                ],
                "recommended_action": "Complete a baseline assessment to measure initial understanding and calibrate forgetting risk.",
                "confidence_statement": "Low confidence (baseline prior only) until at least one assessment is recorded.",
                "measured_vs_predicted_note": "No measured quiz score yet; prediction is withheld until baseline calibration.",
            },
        }

    est_ret = float(pred["estimated_retention"])
    fut_score = float(pred["predicted_future_score"])
    confidence = float(pred["confidence"])
    uncertainty = float(pred["uncertainty"])
    factors = pred["factors"]

    latest_score = float(assessments[-1].score_percent or 0.0)
    initial_score = float(assessments[0].score_percent or latest_score)
    score_delta = round(latest_score - initial_score, 1)
    days_since_rev = float(factors["days_since_revision"])
    forgetting_rate = float(factors["forgetting_rate"])
    avg_rt = float(factors["avg_response_time_sec"])

    # Compute independent risk score (0-100, higher = greater risk of forgetting)
    retention_deficit = max(0.0, 100.0 - est_ret)
    decay_pressure = min(30.0, days_since_rev * forgetting_rate * 22.0)
    trend_penalty = max(0.0, -score_delta * 0.4) if len(assessments) >= 2 else 0.0
    revision_buffer = min(18.0, revision_count * 4.5)
    uncertainty_caution = min(8.0, uncertainty * 0.35)

    risk_score = float(np.clip(
        0.55 * retention_deficit + decay_pressure + trend_penalty + uncertainty_caution - revision_buffer,
        4.0,
        98.0,
    ))
    risk_score = round(risk_score, 1)

    if risk_score >= 65.0 or est_ret < 50.0:
        risk_level = "Critical Risk"
    elif risk_score >= 45.0 or est_ret < 65.0:
        risk_level = "High Risk"
    elif risk_score >= 25.0 or est_ret < 80.0:
        risk_level = "Moderate Risk"
    else:
        risk_level = "Low Risk"

    # Build rich Explainable AI (XAI) breakdown
    reasons: List[str] = []
    influencing_data: List[Dict[str, Any]] = []

    if days_since_rev >= 5:
        reasons.append(f"{days_since_rev:.1f} days have elapsed since your last revision or assessment")
    influencing_data.append({
        "factor": "Time since last revision",
        "value": f"{days_since_rev:.1f} days",
        "impact": "high_risk" if days_since_rev >= 7 else ("moderate" if days_since_rev >= 3 else "protective"),
    })

    if latest_score < 70:
        reasons.append(f"latest measured assessment score was {latest_score:.0f}%")
    influencing_data.append({
        "factor": "Latest measured assessment score",
        "value": f"{latest_score:.0f}%",
        "impact": "high_risk" if latest_score < 65 else ("moderate" if latest_score < 80 else "protective"),
    })

    if len(assessments) >= 2:
        influencing_data.append({
            "factor": "Assessment score trajectory",
            "value": f"{score_delta:+.1f}% ({initial_score:.0f}% → {latest_score:.0f}%)",
            "impact": "high_risk" if score_delta < -8 else ("protective" if score_delta >= 5 else "neutral"),
        })
        if score_delta < -8:
            reasons.append(f"recall dropped by {abs(score_delta):.0f}% compared to initial baseline")

    influencing_data.append({
        "factor": "Completed spaced revisions",
        "value": f"{revision_count}",
        "impact": "protective" if revision_count >= 2 else "moderate",
    })
    if revision_count == 0:
        reasons.append("no spaced revision sessions have been logged yet")

    influencing_data.append({
        "factor": "Estimated daily forgetting rate",
        "value": f"{forgetting_rate:.3f}/day",
        "impact": "high_risk" if forgetting_rate > 0.14 else "neutral",
    })

    influencing_data.append({
        "factor": "Average question response time",
        "value": f"{avg_rt:.1f}s",
        "impact": "moderate" if avg_rt > 30 else "protective",
    })

    if not reasons:
        reasons.append(
            f"steady memory stability ({factors['stability_days']:.1f} days) and {latest_score:.0f}% recent performance keep decay risk low"
        )

    why_text = f"Classified as {risk_level} (risk index {risk_score:.0f}/100) because " + "; ".join(reasons) + "."

    if risk_level in ("Critical Risk", "High Risk"):
        action = (
            f"Schedule an active-recall revision for '{topic.name}' today and follow up with a short reassessment "
            "to rebuild memory stability."
        )
    elif risk_level == "Moderate Risk":
        action = f"Review key concepts in '{topic.name}' within 1–2 days before retention drops below 65%."
    else:
        action = f"Maintain current spaced schedule; next check recommended in ~{max(4, round(factors['stability_days'] * 0.5))} days."

    return {
        "topic_id": topic.id,
        "topic_name": topic.name,
        "subject_name": subj.name if subj else "General",
        "risk_level": risk_level,
        "risk_score": risk_score,
        "measured_performance": {
            "initial_score": initial_score,
            "latest_score": latest_score,
            "assessments_count": len(assessments),
            "last_assessed_at": (assessments[-1].completed_at or assessments[-1].created_at).isoformat(),
        },
        "predicted_retention": est_ret,
        "predicted_future_score": fut_score,
        "model_confidence": confidence,
        "uncertainty_band": uncertainty,
        "data_status": pred["data_status"],
        "explainable_ai": {
            "why_at_risk": why_text,
            "influencing_data": influencing_data,
            "recommended_action": action,
            "confidence_statement": (
                f"Model confidence is {round(confidence * 100)}% (±{uncertainty}% uncertainty band) "
                f"using {pred['model_used']}."
            ),
            "measured_vs_predicted_note": (
                f"Measured: {latest_score:.0f}% on your last quiz. "
                f"Predicted: ~{est_ret:.0f}% current retention and ~{fut_score:.0f}% in 5 days without revision."
            ),
        },
    }


def get_all_forgetting_risks(db: Session, user_id: int) -> Dict[str, Any]:
    topics = (
        db.query(Topic)
        .filter(Topic.user_id == user_id, Topic.is_confirmed.is_(True))
        .order_by(Topic.updated_at.desc())
        .all()
    )
    items = [compute_topic_forgetting_risk(db, t) for t in topics]

    distribution = {
        "Critical Risk": 0,
        "High Risk": 0,
        "Moderate Risk": 0,
        "Low Risk": 0,
        "Insufficient Data": 0,
    }
    for it in items:
        distribution[it["risk_level"]] = distribution.get(it["risk_level"], 0) + 1

    # Sort critical/high first
    order = {"Critical Risk": 0, "High Risk": 1, "Moderate Risk": 2, "Low Risk": 3, "Insufficient Data": 4}
    items.sort(key=lambda x: (order.get(x["risk_level"], 5), -(x["risk_score"] or 0)))

    return {
        "distribution": [
            {"risk_level": k, "count": v}
            for k, v in distribution.items()
        ],
        "topics": items,
    }
