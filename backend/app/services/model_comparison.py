import math
from datetime import timezone
from typing import Any, Dict, List

import numpy as np
from sqlalchemy.orm import Session

try:
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.metrics import mean_absolute_error, root_mean_squared_error, roc_auc_score
    from sklearn.neural_network import MLPRegressor
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

from app.models import Assessment, Topic
from app.services.prediction_engine import (
    _PRIOR_X,
    _PRIOR_Y,
    _NumpyBoostedStumps,
    _NumpyRidgeRegressor,
    _difficulty_to_num,
    _forgetting_curve_baseline,
    compute_bkt_mastery,
)


def _ensure_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _calibration_error(y_true_bin: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> float:
    """Expected Calibration Error (ECE) over probability bins."""
    if len(y_true_bin) == 0:
        return 0.0
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        mask = (y_prob >= bins[i]) & (y_prob <= bins[i + 1] if i == n_bins - 1 else y_prob < bins[i + 1])
        if np.any(mask):
            acc = float(np.mean(y_true_bin[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (np.sum(mask) / len(y_true_bin)) * abs(acc - conf)
    return round(float(ece), 3)


def evaluate_scientific_models(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Scientific Model Comparison with STRICT chronological train/test splits (no data leakage):
    1. Ebbinghaus Forgetting Curve Baseline
    2. Bayesian Knowledge Tracing (BKT)
    3. Scikit-learn ML Regression (GradientBoostingRegressor)
    4. Deep Knowledge Tracing (Experimental Sequential MLP over temporal mastery embeddings)

    Evaluates MAE, RMSE, Accuracy (pass >= 70%), AUC (when both classes exist), and Calibration (ECE).
    Never fabricates metrics if fewer than 4 chronological transition pairs exist.
    """
    assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == user_id, Assessment.status == "completed", Assessment.score_percent.isnot(None))
        .order_by(Assessment.completed_at.asc(), Assessment.created_at.asc())
        .all()
    )
    topics_map = {
        t.id: t for t in db.query(Topic).filter(Topic.user_id == user_id).all()
    }

    # Build strictly chronological sequential (prior_history -> next_assessment_score) samples
    by_topic: Dict[int, List[Assessment]] = {}
    chronological_samples: List[Dict[str, Any]] = []

    for a in assessments:
        prior = by_topic.get(a.topic_id, [])
        t = topics_map.get(a.topic_id)
        if prior and t:
            learn_dt = _ensure_utc(t.learning_date) or _ensure_utc(t.created_at)
            curr_dt = _ensure_utc(a.completed_at or a.created_at)
            prev_dt = _ensure_utc(prior[-1].completed_at or prior[-1].created_at)
            d_learn = max((curr_dt - learn_dt).total_seconds() / 86400.0, 0.05)
            d_rev = max((curr_dt - prev_dt).total_seconds() / 86400.0, 0.05)
            init_s = float(prior[0].score_percent)
            prev_s = float(prior[-1].score_percent)
            rt = float(np.mean([p.avg_response_time_sec or 18.0 for p in prior]))
            diff = float(np.mean([_difficulty_to_num(p.difficulty) for p in prior]))
            bkt = compute_bkt_mastery(prior)

            # Compute exponential decay temporal summary for experimental DKT feature
            seq_scores = [float(p.score_percent) / 100.0 for p in prior]
            recency_weights = [math.exp(-0.25 * (len(seq_scores) - 1 - k)) for k in range(len(seq_scores))]
            dkt_hidden_state = sum(s * w for s, w in zip(seq_scores, recency_weights)) / max(sum(recency_weights), 1e-6)

            chronological_samples.append({
                "timestamp": curr_dt,
                "topic_id": t.id,
                "topic_name": t.name,
                "features": [init_s, prev_s, d_learn, d_rev, float(len(prior) - 1), diff, rt, bkt],
                "dkt_features": [init_s, prev_s, d_learn, d_rev, float(len(prior) - 1), diff, rt, bkt, dkt_hidden_state * 100.0, float(len(prior))],
                "target": float(a.score_percent),
                "bkt_pred": round(bkt * 100.0, 2),
                "ebbinghaus_pred": _forgetting_curve_baseline(init_s, prev_s, d_learn, d_rev, len(prior) - 1, diff, rt)["baseline_retention"],
            })
        by_topic.setdefault(a.topic_id, []).append(a)

    n_samples = len(chronological_samples)
    if n_samples < 4:
        return {
            "data_status": "insufficient_data",
            "total_chronological_pairs": n_samples,
            "minimum_required": 4,
            "split_description": "Chronological split withheld until at least 4 follow-up assessment transitions exist.",
            "conclusion": "Collecting learning data — complete additional follow-up assessments across your topics to run an unbiased chronological model benchmark.",
            "models": [],
            "predictions_preview": [],
        }

    # Strictly chronological split: earliest 60% train, latest 40% test (zero future leakage)
    split_idx = max(2, int(n_samples * 0.6))
    if split_idx >= n_samples:
        split_idx = n_samples - 1

    train_items = chronological_samples[:split_idx]
    test_items = chronological_samples[split_idx:]

    X_train = np.array([it["features"] for it in train_items], dtype=float)
    y_train = np.array([it["target"] for it in train_items], dtype=float)
    X_test = np.array([it["features"] for it in test_items], dtype=float)
    y_test = np.array([it["target"] for it in test_items], dtype=float)

    # Regularize small personal train split with cognitive prior (personal observations weighted 5x)
    X_aug = np.vstack([_PRIOR_X, X_train])
    y_aug = np.concatenate([_PRIOR_Y, y_train])
    weights = np.concatenate([np.ones(len(_PRIOR_Y)), np.full(len(y_train), 5.0)])

    dkt_prior_extra = np.column_stack([
        _PRIOR_X,
        _PRIOR_X[:, 1],  # hidden state proxy
        _PRIOR_X[:, 4] + 1.0,
    ])
    X_dkt_train = np.vstack([dkt_prior_extra, np.array([it["dkt_features"] for it in train_items], dtype=float)])
    X_dkt_test = np.array([it["dkt_features"] for it in test_items], dtype=float)

    if HAS_SKLEARN:
        gbr_pipe = Pipeline([
            ("scaler", StandardScaler()),
            ("gbr", GradientBoostingRegressor(n_estimators=70, max_depth=3, learning_rate=0.07, random_state=42)),
        ])
        gbr_pipe.fit(X_aug, y_aug, gbr__sample_weight=weights)
        ml_preds = np.clip(gbr_pipe.predict(X_test), 0.0, 100.0)

        dkt_pipe = Pipeline([
            ("scaler", StandardScaler()),
            ("mlp", MLPRegressor(hidden_layer_sizes=(32, 16), max_iter=500, random_state=42, alpha=0.5)),
        ])
        dkt_pipe.fit(X_dkt_train, y_aug)
        dkt_preds = np.clip(dkt_pipe.predict(X_dkt_test), 0.0, 100.0)
    else:
        ml_model = _NumpyBoostedStumps(n_estimators=35, lr=0.12).fit(X_aug, y_aug, sample_weight=weights)
        ml_preds = np.clip(ml_model.predict(X_test), 0.0, 100.0)
        dkt_model = _NumpyRidgeRegressor(alpha=3.0).fit(X_dkt_train, y_aug, sample_weight=weights)
        dkt_preds = np.clip(dkt_model.predict(X_dkt_test), 0.0, 100.0)

    ebb_preds = np.array([it["ebbinghaus_pred"] for it in test_items], dtype=float)
    bkt_preds = np.array([it["bkt_pred"] for it in test_items], dtype=float)

    y_bin = (y_test >= 70.0).astype(int)
    has_both_classes = len(np.unique(y_bin)) == 2

    def _numpy_auc(yt: np.ndarray, yp: np.ndarray) -> float:
        pos = yp[yt == 1]
        neg = yp[yt == 0]
        if len(pos) == 0 or len(neg) == 0:
            return 0.5
        wins = sum(float(np.sum(p > neg)) + 0.5 * float(np.sum(p == neg)) for p in pos)
        return wins / (len(pos) * len(neg))

    def score_model(name: str, role: str, preds: np.ndarray) -> Dict[str, Any]:
        mae = round(float(np.mean(np.abs(y_test - preds))), 2)
        rmse = round(float(np.sqrt(np.mean((y_test - preds) ** 2))), 2)
        probs = np.clip(preds / 100.0, 0.01, 0.99)
        pred_bin = (preds >= 70.0).astype(int)
        acc = round(float(np.mean(pred_bin == y_bin)) * 100.0, 1)
        if has_both_classes:
            auc = round(float(roc_auc_score(y_bin, probs)), 3) if HAS_SKLEARN else round(_numpy_auc(y_bin, probs), 3)
        else:
            auc = None
        ece = _calibration_error(y_bin, probs)
        return {
            "model_name": name,
            "category": role,
            "mae": mae,
            "rmse": rmse,
            "accuracy_pct": acc,
            "auc": auc,
            "calibration_ece": ece,
            "test_samples": len(y_test),
        }

    models_eval = [
        score_model("Ebbinghaus Forgetting Curve", "Cognitive Baseline", ebb_preds),
        score_model("Bayesian Knowledge Tracing (BKT)", "Probabilistic Mastery", bkt_preds),
        score_model("ML Regression (Gradient Boosting)", "Adaptive ML", ml_preds),
        score_model("Deep Knowledge Tracing (Experimental MLP)", "Experimental Sequence Model", dkt_preds),
    ]

    # Identify empirically lowest RMSE on THIS held-out split without overclaiming
    best_by_rmse = min(models_eval, key=lambda m: m["rmse"])
    if len(test_items) < 5:
        conclusion = (
            f"Evaluated on {len(test_items)} chronological test point(s) (trained on {len(train_items)} earlier transitions). "
            f"On this small holdout, '{best_by_rmse['model_name']}' achieved RMSE {best_by_rmse['rmse']}%. "
            "Sample size is still small—more longitudinal assessments are needed before concluding a definitive winner."
        )
    else:
        conclusion = (
            f"Chronological evaluation ({len(train_items)} train / {len(test_items)} test transitions): "
            f"'{best_by_rmse['model_name']}' recorded the lowest held-out RMSE ({best_by_rmse['rmse']}%) "
            f"and MAE ({best_by_rmse['mae']}%)."
        )

    preview = [
        {
            "date": it["timestamp"].strftime("%Y-%m-%d"),
            "topic_name": it["topic_name"],
            "actual_score": round(it["target"], 1),
            "ebbinghaus_pred": round(float(ebb_preds[i]), 1),
            "bkt_pred": round(float(bkt_preds[i]), 1),
            "ml_pred": round(float(ml_preds[i]), 1),
            "dkt_pred": round(float(dkt_preds[i]), 1),
        }
        for i, it in enumerate(test_items)
    ]

    return {
        "data_status": "evaluated",
        "total_chronological_pairs": n_samples,
        "train_count": len(train_items),
        "test_count": len(test_items),
        "split_description": f"Strict chronological split: earliest {len(train_items)} transitions → latest {len(test_items)} held-out future assessments.",
        "auc_note": None if has_both_classes else "AUC omitted because all test assessments fell in the same pass/fail class (≥70%).",
        "conclusion": conclusion,
        "models": models_eval,
        "predictions_preview": preview,
    }
