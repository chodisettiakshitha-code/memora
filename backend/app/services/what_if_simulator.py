from datetime import datetime, timezone
from typing import Any, Dict, List

import numpy as np
from sqlalchemy.orm import Session

from app.models import Assessment, LearningSession, RevisionSchedule, Topic
from app.services.prediction_engine import (
    _difficulty_to_num,
    _forgetting_curve_baseline,
    _train_student_ml_models,
    compute_bkt_mastery,
    predict_topic_retention,
)


def _simulate_trajectory(
    ml_bundle: Dict[str, Any],
    initial_score: float,
    latest_score: float,
    days_since_learning: float,
    days_since_revision: float,
    revision_count: int,
    difficulty_factor: float,
    avg_rt: float,
    bkt: float,
    uncertainty: float,
    horizon_days: int,
    practice_days: List[int],
    mode: str,
) -> List[Dict[str, Any]]:
    points = []
    cur_latest = latest_score
    cur_rev_count = revision_count
    cur_d_rev = days_since_revision
    cur_bkt = bkt

    for day in range(0, horizon_days + 1):
        if day in practice_days:
            # Hypothetical spaced revision boosts stability and expected recall anchor
            cur_rev_count += 1
            cur_d_rev = 0.0
            cur_latest = float(np.clip(cur_latest + (100.0 - cur_latest) * 0.35, 25.0, 96.0))
            cur_bkt = float(np.clip(cur_bkt + (1.0 - cur_bkt) * 0.25, 0.1, 0.99))

        d_learn = days_since_learning + day
        vec = np.array(
            [initial_score, cur_latest, d_learn, cur_d_rev, float(cur_rev_count), difficulty_factor, avg_rt, cur_bkt],
            dtype=float,
        ).reshape(1, -1)

        base_val = _forgetting_curve_baseline(
            initial_score, cur_latest, d_learn, cur_d_rev, cur_rev_count, difficulty_factor, avg_rt
        )["baseline_retention"]
        gbr_val = float(ml_bundle["gbr"].predict(vec)[0])
        rf_val = float(ml_bundle["rf"].predict(vec)[0])
        ml_val = 0.55 * gbr_val + 0.45 * rf_val

        weight_ml = 0.65 if mode == "personalized_ml" else (0.50 if mode == "hybrid_adaptive" else 0.35)
        est = float(np.clip(round((1.0 - weight_ml) * base_val + weight_ml * ml_val, 1), 5.0, 99.0))
        spread = round(min(28.0, uncertainty * (1.0 + day * 0.045)), 1)

        points.append({
            "day": day,
            "predicted_retention": est,
            "lower_bound": round(max(0.0, est - spread), 1),
            "upper_bound": round(min(100.0, est + spread), 1),
            "revised_on_day": day in practice_days,
        })
        cur_d_rev += 1.0

    return points


def run_what_if_simulation(
    db: Session,
    user_id: int,
    topic_id: int,
    scenario: str,
    days_ahead: int = 7,
    practice_count: int = 3,
) -> Dict[str, Any]:
    """
    What-If Knowledge Simulator:
    - wait_days: What if I don't revise this topic for N days?
    - revise_today: What if I revise it today?
    - practice_n_times: What if I practice this topic N times?
    - best_topic_first: Which topic should I revise first?
    All hypothetical outputs include uncertainty ranges and explicit non-guarantee disclaimers.
    """
    now = datetime.now(timezone.utc)

    if scenario == "best_topic_first":
        topics = db.query(Topic).filter(Topic.user_id == user_id, Topic.is_confirmed.is_(True)).all()
        ranked = []
        for t in topics:
            pred = predict_topic_retention(db, t, persist_record=False, now=now)
            if pred["estimated_retention"] is None:
                continue
            cur = pred["estimated_retention"]
            fut = pred["predicted_future_score"] or cur
            drop = round(max(0.0, cur - fut), 1)
            urgency_score = round((100.0 - cur) * 0.65 + drop * 1.4, 1)
            ranked.append({
                "topic_id": t.id,
                "topic_name": t.name,
                "current_retention": cur,
                "predicted_in_5_days_without_revision": fut,
                "projected_drop": drop,
                "uncertainty": pred["uncertainty"],
                "priority_rank_score": urgency_score,
            })
        ranked.sort(key=lambda x: x["priority_rank_score"], reverse=True)
        if not ranked:
            return {
                "scenario": scenario,
                "data_status": "collecting_learning_data",
                "summary": "Insufficient calibrated data. Complete at least one baseline assessment first.",
                "ranked_topics": [],
                "disclaimer": "Hypothetical recommendations require at least one measured baseline assessment.",
            }
        top = ranked[0]
        return {
            "scenario": scenario,
            "data_status": "calibrated",
            "summary": (
                f"Revise '{top['topic_name']}' first: estimated retention is ~{top['current_retention']}% "
                f"(±{top['uncertainty']}%) with a projected {top['projected_drop']}% drop over the next 5 days without review."
            ),
            "ranked_topics": ranked[:6],
            "disclaimer": "Hypothetical ranking derived from your ML decay model; not a guaranteed exam outcome.",
        }

    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == user_id).first()
    if not topic:
        raise ValueError("Topic not found.")

    pred = predict_topic_retention(db, topic, persist_record=False, now=now)
    if pred["estimated_retention"] is None:
        return {
            "scenario": scenario,
            "topic_id": topic.id,
            "topic_name": topic.name,
            "data_status": "collecting_learning_data",
            "summary": "Collecting learning data — take a baseline assessment before running What-If simulations on this topic.",
            "baseline_curve": [],
            "simulated_curve": [],
            "disclaimer": "Hypothetical simulation requires baseline calibration data.",
        }

    assessments = (
        db.query(Assessment)
        .filter(Assessment.topic_id == topic.id, Assessment.user_id == user_id, Assessment.status == "completed")
        .order_by(Assessment.completed_at.asc())
        .all()
    )
    revisions_done = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.topic_id == topic.id, RevisionSchedule.user_id == user_id, RevisionSchedule.status == "completed")
        .count()
    )
    sessions_done = (
        db.query(LearningSession)
        .filter(LearningSession.topic_id == topic.id, LearningSession.user_id == user_id, LearningSession.session_type.in_(["revision", "practice"]))
        .count()
    )
    rev_count = max(revisions_done, sessions_done) + max(0, len(assessments) - 1)
    ml_bundle = _train_student_ml_models(db, user_id)
    f = pred["factors"]
    diff_num = float(np.mean([_difficulty_to_num(a.difficulty) for a in assessments])) if assessments else 1.0
    bkt = compute_bkt_mastery(assessments)

    horizon = max(3, min(days_ahead, 30))
    baseline_curve = _simulate_trajectory(
        ml_bundle,
        f["initial_score"],
        f["latest_score"],
        f["days_since_learning"],
        f["days_since_revision"],
        rev_count,
        diff_num,
        f["avg_response_time_sec"],
        bkt,
        pred["uncertainty"],
        horizon,
        practice_days=[],
        mode=pred["data_status"],
    )

    if scenario == "wait_days":
        practice_days: List[int] = []
        end_pt = baseline_curve[-1]
        summary = (
            f"If you do not revise '{topic.name}' for {horizon} days, estimated retention is projected "
            f"to fall from ~{pred['estimated_retention']}% to ~{end_pt['predicted_retention']}% "
            f"(range {end_pt['lower_bound']}%–{end_pt['upper_bound']}%)."
        )
        simulated_curve = baseline_curve
    elif scenario == "revise_today":
        practice_days = [0]
        simulated_curve = _simulate_trajectory(
            ml_bundle,
            f["initial_score"],
            f["latest_score"],
            f["days_since_learning"],
            f["days_since_revision"],
            rev_count,
            diff_num,
            f["avg_response_time_sec"],
            bkt,
            pred["uncertainty"],
            horizon,
            practice_days=practice_days,
            mode=pred["data_status"],
        )
        end_base = baseline_curve[-1]["predicted_retention"]
        end_sim = simulated_curve[-1]["predicted_retention"]
        delta = round(end_sim - end_base, 1)
        summary = (
            f"Revising '{topic.name}' today is projected to keep {horizon}-day retention near "
            f"~{end_sim}% (range {simulated_curve[-1]['lower_bound']}%–{simulated_curve[-1]['upper_bound']}%), "
            f"compared to ~{end_base}% without revision ({delta:+.1f}% estimated benefit)."
        )
    else:  # practice_n_times
        count = max(1, min(practice_count, 7))
        step = max(1, horizon // count)
        practice_days = [min(horizon, i * step) for i in range(count)]
        simulated_curve = _simulate_trajectory(
            ml_bundle,
            f["initial_score"],
            f["latest_score"],
            f["days_since_learning"],
            f["days_since_revision"],
            rev_count,
            diff_num,
            f["avg_response_time_sec"],
            bkt,
            pred["uncertainty"],
            horizon,
            practice_days=practice_days,
            mode=pred["data_status"],
        )
        end_base = baseline_curve[-1]["predicted_retention"]
        end_sim = simulated_curve[-1]["predicted_retention"]
        delta = round(end_sim - end_base, 1)
        summary = (
            f"Practicing '{topic.name}' {count} times over {horizon} days (days {practice_days}) is projected "
            f"to reach ~{end_sim}% retention (range {simulated_curve[-1]['lower_bound']}%–{simulated_curve[-1]['upper_bound']}%), "
            f"an estimated {delta:+.1f}% gain over no revision."
        )

    # Merge for easy side-by-side charting
    comparison_series = [
        {
            "day": f"D+{b['day']}",
            "without_revision": b["predicted_retention"],
            "with_scenario": s["predicted_retention"],
            "lower_bound": s["lower_bound"],
            "upper_bound": s["upper_bound"],
        }
        for b, s in zip(baseline_curve, simulated_curve)
    ]

    return {
        "scenario": scenario,
        "topic_id": topic.id,
        "topic_name": topic.name,
        "data_status": pred["data_status"],
        "confidence": pred["confidence"],
        "uncertainty": pred["uncertainty"],
        "summary": summary,
        "comparison_series": comparison_series,
        "disclaimer": (
            "Hypothetical simulation based on your current forgetting rate and ML model. "
            "Actual retention depends on study depth and recall quality—this is an estimate, not a guaranteed outcome."
        ),
    }
