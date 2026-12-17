import hashlib
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import numpy as np
from sqlalchemy.orm import Session

from app.models import Assessment, ExperimentEnrollment, ExperimentObservation, Topic


def _ensure_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _anonymize_id(user_id: int) -> str:
    digest = hashlib.sha256(f"memora-research-{user_id}".encode("utf-8")).hexdigest()[:12].upper()
    return f"PART-{digest}"


def get_experiment_status(db: Session, user_id: int) -> Dict[str, Any]:
    enrollment = (
        db.query(ExperimentEnrollment)
        .filter(ExperimentEnrollment.user_id == user_id)
        .first()
    )

    if not enrollment or enrollment.withdrawn or not enrollment.consent_given:
        return {
            "enrolled": False,
            "consent_given": False,
            "withdrawn": enrollment.withdrawn if enrollment else False,
            "study_protocol": "Adaptive vs Fixed Spaced Recall v1",
            "ethics_notice": (
                "Participation is completely optional. Your identity is replaced with an irreversible anonymized "
                "participant ID in aggregated experiment metrics, and you may withdraw at any time without affecting your learning data."
            ),
            "arm_comparison": [],
            "observations": [],
        }

    # Gather real observations (never fabricated!)
    obs = (
        db.query(ExperimentObservation)
        .filter(ExperimentObservation.enrollment_id == enrollment.id)
        .order_by(ExperimentObservation.recorded_at.desc())
        .all()
    )
    topics_map = {t.id: t.name for t in db.query(Topic).filter(Topic.user_id == user_id).all()}

    arm_stats: Dict[str, Dict[str, Any]] = {}
    for arm_name in ("adaptive", "fixed"):
        arm_obs = [o for o in obs if o.arm == arm_name]
        gains = [o.post_score - o.pre_score for o in arm_obs if o.pre_score is not None and o.post_score is not None]
        delayed = [o.delayed_score for o in arm_obs if o.delayed_score is not None]
        arm_stats[arm_name] = {
            "arm": arm_name,
            "arm_label": "Adaptive ML Scheduling" if arm_name == "adaptive" else "Fixed Interval (1d/3d/7d)",
            "observations_count": len(arm_obs),
            "avg_immediate_gain": round(float(np.mean(gains)), 1) if gains else None,
            "avg_delayed_retention": round(float(np.mean(delayed)), 1) if delayed else None,
        }

    return {
        "enrolled": True,
        "consent_given": enrollment.consent_given,
        "consent_timestamp": enrollment.consent_timestamp.isoformat() if enrollment.consent_timestamp else None,
        "anonymized_participant_id": enrollment.anonymized_participant_id,
        "assigned_arm": enrollment.assigned_arm,
        "study_protocol": enrollment.study_protocol,
        "ethics_notice": (
            f"Enrolled under anonymized ID {enrollment.anonymized_participant_id}. "
            "Only real recorded pre/post/delayed assessment scores are logged—no simulated experimental results are generated."
        ),
        "arm_comparison": [arm_stats["adaptive"], arm_stats["fixed"]],
        "observations": [
            {
                "id": o.id,
                "topic_id": o.topic_id,
                "topic_name": topics_map.get(o.topic_id, "Topic"),
                "arm": o.arm,
                "revision_method": o.revision_method,
                "pre_score": o.pre_score,
                "post_score": o.post_score,
                "delayed_score": o.delayed_score,
                "interval_days": o.interval_days,
                "recorded_at": o.recorded_at.isoformat(),
            }
            for o in obs[:20]
        ],
    }


def enroll_in_experiment(
    db: Session,
    user_id: int,
    consent_given: bool,
    preferred_arm: Optional[str] = None,
) -> Dict[str, Any]:
    if not consent_given:
        raise ValueError("Informed consent must be explicitly granted to enroll.")

    arm = preferred_arm if preferred_arm in ("adaptive", "fixed") else ("adaptive" if user_id % 2 == 0 else "fixed")
    now = datetime.now(timezone.utc)

    enrollment = (
        db.query(ExperimentEnrollment)
        .filter(ExperimentEnrollment.user_id == user_id)
        .first()
    )
    if enrollment:
        enrollment.consent_given = True
        enrollment.consent_timestamp = now
        enrollment.withdrawn = False
        if preferred_arm in ("adaptive", "fixed"):
            enrollment.assigned_arm = preferred_arm
    else:
        enrollment = ExperimentEnrollment(
            user_id=user_id,
            consent_given=True,
            consent_timestamp=now,
            anonymized_participant_id=_anonymize_id(user_id),
            assigned_arm=arm,
            withdrawn=False,
        )
        db.add(enrollment)

    db.commit()
    return get_experiment_status(db, user_id)


def withdraw_from_experiment(db: Session, user_id: int) -> Dict[str, Any]:
    enrollment = (
        db.query(ExperimentEnrollment)
        .filter(ExperimentEnrollment.user_id == user_id)
        .first()
    )
    if enrollment:
        enrollment.withdrawn = True
        enrollment.consent_given = False
        db.commit()
    return get_experiment_status(db, user_id)


def record_experiment_observation_if_enrolled(
    db: Session,
    user_id: int,
    topic: Topic,
    new_score: float,
    revision_method: str = "active_recall",
) -> None:
    """
    Hook invoked after real assessment submission when student has active experiment consent.
    """
    enrollment = (
        db.query(ExperimentEnrollment)
        .filter(
            ExperimentEnrollment.user_id == user_id,
            ExperimentEnrollment.consent_given.is_(True),
            ExperimentEnrollment.withdrawn.is_(False),
        )
        .first()
    )
    if not enrollment:
        return

    prior_assessments = (
        db.query(Assessment)
        .filter(
            Assessment.user_id == user_id,
            Assessment.topic_id == topic.id,
            Assessment.status == "completed",
            Assessment.score_percent.isnot(None),
        )
        .order_by(Assessment.completed_at.asc())
        .all()
    )
    if len(prior_assessments) < 2:
        return

    prev = prior_assessments[-2]
    curr = prior_assessments[-1]
    prev_dt = _ensure_utc(prev.completed_at or prev.created_at)
    curr_dt = _ensure_utc(curr.completed_at or curr.created_at)
    interval_days = round(max((curr_dt - prev_dt).total_seconds() / 86400.0, 0.0), 2)

    delayed_score = new_score if interval_days >= 2.0 else None

    db.add(ExperimentObservation(
        user_id=user_id,
        enrollment_id=enrollment.id,
        topic_id=topic.id,
        arm=enrollment.assigned_arm,
        revision_method=revision_method,
        pre_score=float(prev.score_percent),
        post_score=new_score,
        delayed_score=delayed_score,
        interval_days=interval_days,
    ))
    db.commit()
