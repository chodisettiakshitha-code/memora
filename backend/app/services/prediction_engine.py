import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import numpy as np
from sqlalchemy.orm import Session

try:
    from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

from app.models import Assessment, LearningSession, RetentionRecord, RevisionSchedule, Topic


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_bkt_mastery(assessments: List[Assessment]) -> float:
    """
    Bayesian Knowledge Tracing (BKT) posterior mastery probability P(L_n)
    across ordered completed assessments for a topic.
    """
    if not assessments:
        return 0.35

    # Calibrated BKT parameters
    p_l = 0.30   # P(L0): prior mastery
    p_t = 0.22   # P(T): probability of learning transition per practice opportunity
    p_g = 0.18   # P(G): guess probability
    p_s = 0.12   # P(S): slip probability

    ordered = sorted(assessments, key=lambda a: _ensure_utc(a.completed_at or a.created_at))
    for assess in ordered:
        score = float(assess.score_percent if assess.score_percent is not None else 50.0) / 100.0
        # Weight observation by correctness fraction across questions
        total_q = max(assess.total_questions or 5, 1)
        correct_obs = round(score * total_q)
        incorrect_obs = total_q - correct_obs

        for _ in range(correct_obs):
            num = p_l * (1.0 - p_s)
            den = num + (1.0 - p_l) * p_g
            p_l_given_obs = num / max(den, 1e-6)
            p_l = p_l_given_obs + (1.0 - p_l_given_obs) * p_t

        for _ in range(incorrect_obs):
            num = p_l * p_s
            den = num + (1.0 - p_l) * (1.0 - p_g)
            p_l_given_obs = num / max(den, 1e-6)
            p_l = p_l_given_obs + (1.0 - p_l_given_obs) * p_t

    return float(np.clip(p_l, 0.05, 0.99))


def _forgetting_curve_baseline(
    initial_score: float,
    latest_score: float,
    days_since_learning: float,
    days_since_revision: float,
    revision_count: int,
    difficulty_factor: float,
    avg_response_time: float,
) -> Dict[str, float]:
    """
    Ebbinghaus + spaced-repetition stability baseline model.
    R(t) = initial_strength * exp(-t / S)
    where memory stability S (in days) increases with spaced revisions and strong recall.
    """
    # Effective anchor strength from latest verified assessment
    anchor = (0.35 * initial_score + 0.65 * latest_score) / 100.0
    anchor = float(np.clip(anchor, 0.15, 0.99))

    # Memory stability S in days
    # Baseline half-life ~ 4-7 days, reinforced exponentially by spaced revisions
    response_penalty = 0.08 if avg_response_time > 45.0 else (0.0 if avg_response_time <= 25.0 else 0.04)
    stability_days = (
        3.5
        + 6.5 * anchor
        + 5.5 * (revision_count ** 1.15)
        - 1.4 * (difficulty_factor - 1.0)
        - response_penalty * 5.0
    )
    stability_days = max(stability_days, 1.8)

    t_effective = max(days_since_revision, 0.0)
    retention = anchor * math.exp(-t_effective / stability_days) * 100.0
    retention = float(np.clip(retention, 5.0, 99.0))

    # Daily forgetting rate lambda = 1 / S
    forgetting_rate = float(round(1.0 / stability_days, 4))

    return {
        "baseline_retention": round(retention, 2),
        "stability_days": round(stability_days, 2),
        "forgetting_rate": forgetting_rate,
    }


def _generate_cognitive_prior_samples() -> tuple[np.ndarray, np.ndarray]:
    """
    Mechanistic cognitive-memory prior derived from Ebbinghaus retention curves
    used strictly to regularize the sklearn model when a student has sparse personal
    history, never overriding real observations when sufficient personal data exists.
    """
    rng = np.random.default_rng(42)
    X_list = []
    y_list = []
    for _ in range(180):
        init_s = rng.uniform(35, 98)
        latest_s = float(np.clip(init_s + rng.normal(0, 12), 20, 100))
        d_learn = rng.uniform(0.2, 45.0)
        d_rev = rng.uniform(0.1, min(d_learn, 30.0))
        rev_cnt = int(rng.integers(0, 6))
        diff = rng.uniform(0.8, 1.35)
        rt = rng.uniform(6.0, 65.0)
        bkt = float(np.clip(latest_s / 100.0 * 0.85 + 0.1, 0.1, 0.98))

        base = _forgetting_curve_baseline(init_s, latest_s, d_learn, d_rev, rev_cnt, diff, rt)
        target = float(np.clip(base["baseline_retention"] + (bkt - 0.5) * 8.0, 5.0, 99.0))
        X_list.append([init_s, latest_s, d_learn, d_rev, rev_cnt, diff, rt, bkt])
        y_list.append(target)

    return np.array(X_list, dtype=float), np.array(y_list, dtype=float)


_PRIOR_X, _PRIOR_Y = _generate_cognitive_prior_samples()


def _difficulty_to_num(difficulty: str) -> float:
    mapping = {"easy": 0.85, "medium": 1.0, "adaptive": 1.05, "hard": 1.25}
    return mapping.get((difficulty or "medium").lower(), 1.0)


def _extract_feature_vector(
    topic: Topic,
    assessments: List[Assessment],
    revision_count: int,
    now: datetime,
) -> Dict[str, Any]:
    completed = [a for a in assessments if a.status == "completed" and a.score_percent is not None]
    ordered = sorted(completed, key=lambda a: _ensure_utc(a.completed_at or a.created_at))

    learning_dt = _ensure_utc(topic.learning_date) or now
    days_since_learning = max((now - learning_dt).total_seconds() / 86400.0, 0.0)

    last_rev_dt = _ensure_utc(topic.last_revised_at)
    if ordered:
        last_assess_dt = _ensure_utc(ordered[-1].completed_at or ordered[-1].created_at)
        if last_rev_dt is None or (last_assess_dt and last_assess_dt > last_rev_dt):
            last_rev_dt = last_assess_dt

    ref_dt = last_rev_dt or learning_dt
    days_since_revision = max((now - ref_dt).total_seconds() / 86400.0, 0.0)

    initial_score = float(ordered[0].score_percent) if ordered else float(topic.initial_score or 55.0)
    latest_score = float(ordered[-1].score_percent) if ordered else float(topic.latest_score or initial_score)
    avg_rt = float(np.mean([a.avg_response_time_sec or 18.0 for a in ordered])) if ordered else 20.0
    diff_num = float(np.mean([_difficulty_to_num(a.difficulty) for a in ordered])) if ordered else 1.0
    bkt = compute_bkt_mastery(ordered)

    return {
        "has_assessments": len(ordered) > 0,
        "assessment_count": len(ordered),
        "initial_score": initial_score,
        "latest_score": latest_score,
        "days_since_learning": days_since_learning,
        "days_since_revision": days_since_revision,
        "revision_count": revision_count,
        "difficulty_factor": diff_num,
        "avg_response_time": avg_rt,
        "bkt_mastery": bkt,
        "vector": np.array(
            [
                initial_score,
                latest_score,
                days_since_learning,
                days_since_revision,
                float(revision_count),
                diff_num,
                avg_rt,
                bkt,
            ],
            dtype=float,
        ),
    }


class _NumpyRidgeRegressor:
    """Weighted Ridge regression in pure NumPy for serverless environments."""

    def __init__(self, alpha: float = 1.5):
        self.alpha = alpha
        self.mean_ = None
        self.scale_ = None
        self.coef_ = None
        self.intercept_ = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray, sample_weight: Optional[np.ndarray] = None):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        w = np.ones(len(y), dtype=float) if sample_weight is None else np.asarray(sample_weight, dtype=float)
        w_sqrt = np.sqrt(w)[:, None]

        self.mean_ = np.mean(X, axis=0)
        self.scale_ = np.std(X, axis=0)
        self.scale_[self.scale_ < 1e-6] = 1.0
        Xs = (X - self.mean_) / self.scale_

        Xw = Xs * w_sqrt
        yw = y * np.sqrt(w)
        n_features = Xs.shape[1]
        A = Xw.T @ Xw + self.alpha * np.eye(n_features)
        b = Xw.T @ yw
        self.coef_ = np.linalg.solve(A, b)
        self.intercept_ = float(np.average(y - Xs @ self.coef_, weights=w))
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        Xs = (np.asarray(X, dtype=float) - self.mean_) / self.scale_
        return Xs @ self.coef_ + self.intercept_


class _NumpyBoostedStumps:
    """Lightweight weighted gradient-boosted decision stumps in pure NumPy."""

    def __init__(self, n_estimators: int = 35, lr: float = 0.12):
        self.n_estimators = n_estimators
        self.lr = lr
        self.base_ = 60.0
        self.stumps_: List[tuple[int, float, float, float]] = []

    def fit(self, X: np.ndarray, y: np.ndarray, sample_weight: Optional[np.ndarray] = None):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        w = np.ones(len(y), dtype=float) if sample_weight is None else np.asarray(sample_weight, dtype=float)
        self.base_ = float(np.average(y, weights=w))
        pred = np.full(len(y), self.base_, dtype=float)
        self.stumps_ = []

        for _ in range(self.n_estimators):
            res = y - pred
            best = (0, 0.0, 0.0, 0.0, float("inf"))
            for col in range(X.shape[1]):
                vals = np.quantile(X[:, col], [0.25, 0.5, 0.75])
                for thr in vals:
                    left = X[:, col] <= thr
                    right = ~left
                    if not np.any(left) or not np.any(right):
                        continue
                    lv = float(np.average(res[left], weights=w[left]))
                    rv = float(np.average(res[right], weights=w[right]))
                    err = float(np.sum(w[left] * (res[left] - lv) ** 2) + np.sum(w[right] * (res[right] - rv) ** 2))
                    if err < best[4]:
                        best = (col, float(thr), lv, rv, err)
            col, thr, lv, rv, _ = best
            self.stumps_.append((col, thr, lv, rv))
            mask = X[:, col] <= thr
            pred[mask] += self.lr * lv
            pred[~mask] += self.lr * rv
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        out = np.full(X.shape[0], self.base_, dtype=float)
        for col, thr, lv, rv in self.stumps_:
            mask = X[:, col] <= thr
            out[mask] += self.lr * lv
            out[~mask] += self.lr * rv
        return out


def _train_student_ml_models(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Build personalized Scikit-learn models (GradientBoostingRegressor + RandomForestRegressor)
    from the student's actual historical assessments & retention snapshots.
    """
    user_assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == user_id, Assessment.status == "completed", Assessment.score_percent.isnot(None))
        .order_by(Assessment.completed_at.asc())
        .all()
    )

    # Group by topic to build real sequential (features_before_assessment -> observed_score) samples
    by_topic: Dict[int, List[Assessment]] = {}
    for a in user_assessments:
        by_topic.setdefault(a.topic_id, []).append(a)

    personal_X = []
    personal_y = []

    for topic_id, t_assesses in by_topic.items():
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic or len(t_assesses) < 2:
            continue
        learning_dt = _ensure_utc(topic.learning_date) or _ensure_utc(topic.created_at)
        for idx in range(1, len(t_assesses)):
            prior = t_assesses[:idx]
            curr = t_assesses[idx]
            curr_dt = _ensure_utc(curr.completed_at or curr.created_at)
            prev_dt = _ensure_utc(prior[-1].completed_at or prior[-1].created_at)
            d_learn = max((curr_dt - learning_dt).total_seconds() / 86400.0, 0.05)
            d_rev = max((curr_dt - prev_dt).total_seconds() / 86400.0, 0.05)
            init_s = float(prior[0].score_percent)
            prev_s = float(prior[-1].score_percent)
            rt = float(np.mean([p.avg_response_time_sec or 18.0 for p in prior]))
            diff = float(np.mean([_difficulty_to_num(p.difficulty) for p in prior]))
            bkt = compute_bkt_mastery(prior)

            personal_X.append([init_s, prev_s, d_learn, d_rev, float(idx - 1), diff, rt, bkt])
            personal_y.append(float(curr.score_percent))

    personal_count = len(personal_X)

    if personal_count >= 12:
        X_train = np.array(personal_X, dtype=float)
        y_train = np.array(personal_y, dtype=float)
        sample_weights = np.ones(len(y_train))
        mode = "personalized_ml"
    elif personal_count >= 2:
        X_p = np.array(personal_X, dtype=float)
        y_p = np.array(personal_y, dtype=float)
        X_train = np.vstack([_PRIOR_X, X_p])
        y_train = np.concatenate([_PRIOR_Y, y_p])
        # Give personal student observations 6x weight over cognitive prior
        sample_weights = np.concatenate([np.ones(len(_PRIOR_Y)), np.full(len(y_p), 6.0)])
        mode = "hybrid_adaptive"
    else:
        X_train = _PRIOR_X
        y_train = _PRIOR_Y
        sample_weights = np.ones(len(_PRIOR_Y))
        mode = "collecting_learning_data"

    if HAS_SKLEARN:
        gbr = Pipeline([
            ("scaler", StandardScaler()),
            ("model", GradientBoostingRegressor(n_estimators=80, max_depth=3, learning_rate=0.07, random_state=42)),
        ])
        rf = Pipeline([
            ("scaler", StandardScaler()),
            ("model", RandomForestRegressor(n_estimators=80, max_depth=6, random_state=42)),
        ])
        gbr.fit(X_train, y_train, model__sample_weight=sample_weights)
        rf.fit(X_train, y_train, model__sample_weight=sample_weights)
    else:
        gbr = _NumpyBoostedStumps(n_estimators=40, lr=0.12).fit(X_train, y_train, sample_weight=sample_weights)
        rf = _NumpyRidgeRegressor(alpha=2.0).fit(X_train, y_train, sample_weight=sample_weights)

    return {
        "gbr": gbr,
        "rf": rf,
        "mode": mode,
        "personal_observations": personal_count,
        "total_completed_assessments": len(user_assessments),
    }


def predict_topic_retention(
    db: Session,
    topic: Topic,
    persist_record: bool = True,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Predict current knowledge retention, future assessment performance,
    uncertainty bounds, BKT mastery, and 14-day decay trajectory for a topic.
    """
    now = now or datetime.now(timezone.utc)
    assessments = (
        db.query(Assessment)
        .filter(Assessment.topic_id == topic.id, Assessment.user_id == topic.user_id)
        .order_by(Assessment.created_at.asc())
        .all()
    )
    completed_sessions = (
        db.query(LearningSession)
        .filter(
            LearningSession.topic_id == topic.id,
            LearningSession.user_id == topic.user_id,
            LearningSession.session_type.in_(["revision", "practice"]),
            LearningSession.completed.is_(True),
        )
        .count()
    )
    completed_revisions = (
        db.query(RevisionSchedule)
        .filter(
            RevisionSchedule.topic_id == topic.id,
            RevisionSchedule.user_id == topic.user_id,
            RevisionSchedule.status == "completed",
        )
        .count()
    )
    revision_count = max(completed_sessions, completed_revisions) + max(
        0, len([a for a in assessments if a.status == "completed"]) - 1
    )

    feats = _extract_feature_vector(topic, assessments, revision_count, now)

    # Insufficient data check: no completed baseline assessment yet
    if not feats["has_assessments"]:
        days_since = feats["days_since_learning"]
        baseline = _forgetting_curve_baseline(
            initial_score=60.0,
            latest_score=60.0,
            days_since_learning=days_since,
            days_since_revision=days_since,
            revision_count=0,
            difficulty_factor=1.0,
            avg_response_time=20.0,
        )
        topic.current_retention = None
        topic.predicted_future_retention = None
        topic.retention_confidence = 0.25
        topic.retention_uncertainty = 22.0
        topic.forgetting_rate = baseline["forgetting_rate"]
        topic.bkt_mastery = feats["bkt_mastery"]
        topic.data_status = "collecting_learning_data"
        db.commit()

        return {
            "topic_id": topic.id,
            "data_status": "collecting_learning_data",
            "status_label": "Collecting learning data — take a baseline assessment to calibrate predictions",
            "estimated_retention": None,
            "predicted_future_score": None,
            "baseline_curve_estimate": baseline["baseline_retention"],
            "confidence": 0.25,
            "uncertainty": 22.0,
            "bkt_mastery": round(feats["bkt_mastery"] * 100, 1),
            "forgetting_rate": baseline["forgetting_rate"],
            "stability_days": baseline["stability_days"],
            "model_used": "forgetting_curve_prior_uncalibrated",
            "future_curve": [],
            "factors": {
                "days_since_learning": round(days_since, 1),
                "days_since_revision": round(feats["days_since_revision"], 1),
                "revision_count": revision_count,
                "assessment_count": 0,
            },
        }

    # Train / load student's adaptive ML models
    ml_bundle = _train_student_ml_models(db, topic.user_id)
    vec = feats["vector"].reshape(1, -1)

    baseline = _forgetting_curve_baseline(
        initial_score=feats["initial_score"],
        latest_score=feats["latest_score"],
        days_since_learning=feats["days_since_learning"],
        days_since_revision=feats["days_since_revision"],
        revision_count=revision_count,
        difficulty_factor=feats["difficulty_factor"],
        avg_response_time=feats["avg_response_time"],
    )

    gbr_pred = float(ml_bundle["gbr"].predict(vec)[0])
    rf_pred = float(ml_bundle["rf"].predict(vec)[0])
    ml_ensemble = 0.55 * gbr_pred + 0.45 * rf_pred

    # Blend baseline forgetting curve with ML ensemble depending on personal data maturity
    if ml_bundle["mode"] == "personalized_ml":
        est_retention = 0.25 * baseline["baseline_retention"] + 0.75 * ml_ensemble
        model_label = "sklearn_gbr_rf_personalized"
        data_status = "personalized_ml"
    elif ml_bundle["mode"] == "hybrid_adaptive":
        est_retention = 0.45 * baseline["baseline_retention"] + 0.55 * ml_ensemble
        model_label = "hybrid_ebbinghaus_sklearn_gbr_rf"
        data_status = "hybrid_adaptive"
    else:
        est_retention = 0.65 * baseline["baseline_retention"] + 0.35 * ml_ensemble
        model_label = "ebbinghaus_bkt_baseline"
        data_status = "collecting_learning_data" if feats["assessment_count"] < 2 else "hybrid_adaptive"

    est_retention = float(np.clip(round(est_retention, 1), 5.0, 99.0))

    # Predict future assessment performance separately (7 days ahead if unrevised, plus tomorrow)
    future_vec = feats["vector"].copy()
    future_vec[2] += 5.0  # +5 days since learning
    future_vec[3] += 5.0  # +5 days since revision
    future_ml = 0.55 * float(ml_bundle["gbr"].predict(future_vec.reshape(1, -1))[0]) + \
                0.45 * float(ml_bundle["rf"].predict(future_vec.reshape(1, -1))[0])
    future_base = _forgetting_curve_baseline(
        initial_score=feats["initial_score"],
        latest_score=feats["latest_score"],
        days_since_learning=feats["days_since_learning"] + 5.0,
        days_since_revision=feats["days_since_revision"] + 5.0,
        revision_count=revision_count,
        difficulty_factor=feats["difficulty_factor"],
        avg_response_time=feats["avg_response_time"],
    )["baseline_retention"]
    predicted_future_score = float(np.clip(round(0.5 * future_base + 0.5 * future_ml, 1), 5.0, 99.0))

    # Model disagreement + data sparsity => honest uncertainty & confidence
    disagreement = abs(gbr_pred - rf_pred)
    base_uncertainty = 14.0 if feats["assessment_count"] == 1 else (9.5 if feats["assessment_count"] == 2 else 6.0)
    uncertainty = float(round(min(22.0, base_uncertainty + 0.35 * disagreement), 1))
    confidence = float(round(np.clip(1.0 - (uncertainty / 32.0) + min(0.18, feats["assessment_count"] * 0.04), 0.35, 0.94), 2))

    # Build 14-day predicted trajectory
    future_curve = []
    for day_offset in [0, 1, 3, 5, 7, 10, 14]:
        d_vec = feats["vector"].copy()
        d_vec[2] += day_offset
        d_vec[3] += day_offset
        f_base = _forgetting_curve_baseline(
            initial_score=feats["initial_score"],
            latest_score=feats["latest_score"],
            days_since_learning=feats["days_since_learning"] + day_offset,
            days_since_revision=feats["days_since_revision"] + day_offset,
            revision_count=revision_count,
            difficulty_factor=feats["difficulty_factor"],
            avg_response_time=feats["avg_response_time"],
        )["baseline_retention"]
        f_ml = 0.55 * float(ml_bundle["gbr"].predict(d_vec.reshape(1, -1))[0]) + \
               0.45 * float(ml_bundle["rf"].predict(d_vec.reshape(1, -1))[0])
        val = float(np.clip(round(0.55 * f_base + 0.45 * f_ml, 1), 5.0, 99.0))
        spread = round(uncertainty * (1.0 + day_offset * 0.03), 1)
        future_curve.append({
            "day_offset": day_offset,
            "date": (now + timedelta(days=day_offset)).strftime("%Y-%m-%d"),
            "predicted_retention": val,
            "lower_bound": round(max(0.0, val - spread), 1),
            "upper_bound": round(min(100.0, val + spread), 1),
        })

    factors = {
        "initial_score": round(feats["initial_score"], 1),
        "latest_score": round(feats["latest_score"], 1),
        "days_since_learning": round(feats["days_since_learning"], 1),
        "days_since_revision": round(feats["days_since_revision"], 1),
        "revision_count": revision_count,
        "assessment_count": feats["assessment_count"],
        "avg_response_time_sec": round(feats["avg_response_time"], 1),
        "bkt_mastery_pct": round(feats["bkt_mastery"] * 100.0, 1),
        "stability_days": baseline["stability_days"],
        "forgetting_rate": baseline["forgetting_rate"],
    }

    # Update Topic columns
    topic.initial_score = round(feats["initial_score"], 1)
    topic.latest_score = round(feats["latest_score"], 1)
    topic.current_retention = est_retention
    topic.predicted_future_retention = predicted_future_score
    topic.retention_confidence = confidence
    topic.retention_uncertainty = uncertainty
    topic.forgetting_rate = baseline["forgetting_rate"]
    topic.bkt_mastery = round(feats["bkt_mastery"] * 100.0, 1)
    topic.data_status = data_status

    if est_retention < 55.0:
        topic.status = "needs_revision"
    elif est_retention >= 82.0 and feats["assessment_count"] >= 2:
        topic.status = "mastered"
    else:
        topic.status = "active"

    if persist_record:
        rec = RetentionRecord(
            user_id=topic.user_id,
            topic_id=topic.id,
            recorded_at=now,
            estimated_retention=est_retention,
            predicted_next_score=predicted_future_score,
            confidence=confidence,
            uncertainty=uncertainty,
            model_used=model_label,
            bkt_mastery=round(feats["bkt_mastery"] * 100.0, 1),
            forgetting_rate=baseline["forgetting_rate"],
            days_since_learning=round(feats["days_since_learning"], 2),
            days_since_revision=round(feats["days_since_revision"], 2),
            factors_json=json.dumps(factors),
        )
        db.add(rec)

    db.commit()

    return {
        "topic_id": topic.id,
        "data_status": data_status,
        "status_label": (
            "Collecting learning data (baseline calibrated)"
            if data_status == "collecting_learning_data"
            else ("Hybrid Ebbinghaus + Scikit-learn Adaptive Model" if data_status == "hybrid_adaptive" else "Personalized Scikit-learn ML Model")
        ),
        "estimated_retention": est_retention,
        "predicted_future_score": predicted_future_score,
        "confidence": confidence,
        "uncertainty": uncertainty,
        "bkt_mastery": round(feats["bkt_mastery"] * 100.0, 1),
        "forgetting_rate": baseline["forgetting_rate"],
        "stability_days": baseline["stability_days"],
        "model_used": model_label,
        "future_curve": future_curve,
        "factors": factors,
    }
