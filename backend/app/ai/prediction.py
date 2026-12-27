"""Predictive Job Completion & Delay Prediction using scikit-learn.

Important transparency & evaluation notice:
- Models (RandomForestRegressor for delay days + GradientBoostingClassifier for
  delay-risk probability) are trained on a documented synthetic Indian MSME
  job-work dataset (see docs/AI_MODELS_AND_DATASETS.md).
- Predictions are explicitly labelled `is_synthetic_model=True` and must be
  evaluated against real labelled workshop history before relying on them for
  contractual SLA commitments.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from typing import Any, Dict, List, Tuple

import numpy as np
from sqlalchemy.orm import Session

try:
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestRegressor

    HAS_SKLEARN = True
except (ImportError, OSError):
    HAS_SKLEARN = False

from app.models import Challan, DelayPredictionLog, Dispute
from app.reconciliation import compute_challan_reconciliation

PROCESS_COMPLEXITY = {
    "cnc machining": 1.35,
    "turning & grooving": 1.25,
    "heat treatment": 1.30,
    "zinc plating": 1.05,
    "surface passivation": 1.00,
    "laser cutting": 1.10,
    "sheet shearing": 0.90,
}


def _process_factor(process_type: str) -> float:
    low = (process_type or "").lower()
    for key, val in PROCESS_COMPLEXITY.items():
        if key in low:
            return val
    return 1.15


def _generate_synthetic_training_data(n_samples: int = 420) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate a deterministic, documented synthetic MSME job-work dataset.

    Features:
      0: pending_qty (kg)
      1: process_complexity (0.9 - 1.4)
      2: worker_active_load (count of active challans at worker)
      3: worker_ontime_rate (0.3 - 1.0)
      4: worker_prior_delays (0 - 6)
      5: planned_lead_days (2 - 20)
      6: days_elapsed_since_dispatch (0 - 25)
    """
    rng = np.random.default_rng(42)
    pending_qty = rng.uniform(15.0, 450.0, n_samples)
    complexity = rng.choice([0.90, 1.05, 1.15, 1.25, 1.35], size=n_samples)
    active_load = rng.integers(1, 8, size=n_samples).astype(float)
    ontime_rate = rng.uniform(0.35, 0.98, n_samples)
    prior_delays = rng.integers(0, 6, size=n_samples).astype(float)
    planned_lead = rng.uniform(3.0, 16.0, n_samples)
    days_elapsed = rng.uniform(0.0, 18.0, n_samples)

    X = np.column_stack(
        [pending_qty, complexity, active_load, ontime_rate, prior_delays, planned_lead, days_elapsed]
    )

    # Underlying synthetic delay-days relationship + Gaussian noise
    raw_delay = (
        (pending_qty / 140.0) * complexity
        + (active_load * 0.65)
        + (prior_delays * 0.95)
        - (ontime_rate * 4.2)
        + np.maximum(0.0, days_elapsed - planned_lead) * 0.85
        + rng.normal(0.0, 0.8, n_samples)
    )
    delay_days = np.clip(np.round(raw_delay, 1), -2.0, 21.0)
    is_delayed = (delay_days > 1.0).astype(int)
    return X, delay_days, is_delayed


class _NumpyFallbackRegressor:
    """Pure-NumPy Ridge Regression fallback when sklearn DLLs are blocked by OS policy."""

    def __init__(self, l2: float = 1.0):
        self.l2 = l2
        self.coef_: np.ndarray | None = None
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "_NumpyFallbackRegressor":
        self.mean_ = X.mean(axis=0)
        self.std_ = np.where(X.std(axis=0) > 1e-6, X.std(axis=0), 1.0)
        Xn = np.column_stack([np.ones(len(X)), (X - self.mean_) / self.std_])
        reg_eye = np.eye(Xn.shape[1]) * self.l2
        reg_eye[0, 0] = 0.0
        self.coef_ = np.linalg.solve(Xn.T @ Xn + reg_eye, Xn.T @ y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        Xn = np.column_stack([np.ones(len(X)), (X - self.mean_) / self.std_])
        return Xn @ self.coef_


class _NumpyFallbackClassifier:
    """Pure-NumPy L2 Logistic Regression fallback when sklearn DLLs are blocked by OS policy."""

    def __init__(self, lr: float = 0.15, steps: int = 400):
        self.lr = lr
        self.steps = steps
        self.w: np.ndarray | None = None
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "_NumpyFallbackClassifier":
        self.mean_ = X.mean(axis=0)
        self.std_ = np.where(X.std(axis=0) > 1e-6, X.std(axis=0), 1.0)
        Xn = np.column_stack([np.ones(len(X)), (X - self.mean_) / self.std_])
        self.w = np.zeros(Xn.shape[1])
        for _ in range(self.steps):
            logits = np.clip(Xn @ self.w, -20.0, 20.0)
            preds = 1.0 / (1.0 + np.exp(-logits))
            grad = (Xn.T @ (preds - y)) / len(y) + 0.01 * self.w
            self.w -= self.lr * grad
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        Xn = np.column_stack([np.ones(len(X)), (X - self.mean_) / self.std_])
        logits = np.clip(Xn @ self.w, -20.0, 20.0)
        p1 = 1.0 / (1.0 + np.exp(-logits))
        return np.column_stack([1.0 - p1, p1])


@lru_cache(maxsize=1)
def _get_trained_models() -> Tuple[Any, Any, str]:
    X, y_days, y_cls = _generate_synthetic_training_data()
    if HAS_SKLEARN:
        reg = RandomForestRegressor(n_estimators=80, max_depth=8, random_state=42)
        reg.fit(X, y_days)
        clf = GradientBoostingClassifier(n_estimators=80, max_depth=3, random_state=42)
        clf.fit(X, y_cls)
        return reg, clf, "scikit-learn (RandomForestRegressor + GradientBoostingClassifier)"

    reg = _NumpyFallbackRegressor().fit(X, y_days)
    clf = _NumpyFallbackClassifier().fit(X, y_cls)
    return reg, clf, "NumPy Ridge + Logistic Regression (OS-safe fallback for blocked sklearn DLL)"


def predict_challan_delays(db: Session, workshop_id: int, persist_logs: bool = False) -> Dict[str, Any]:
    reg, clf, engine_label = _get_trained_models()
    today = date.today()

    all_challans = (
        db.query(Challan)
        .filter(Challan.workshop_id == workshop_id, Challan.status != "cancelled")
        .all()
    )

    # Compute worker historical stats from live DB
    worker_stats: Dict[int, Dict[str, float]] = {}
    for c in all_challans:
        ws = worker_stats.setdefault(c.worker_id, {"total": 0, "active": 0, "delayed": 0})
        ws["total"] += 1
        if c.status not in ("reconciled", "cancelled"):
            ws["active"] += 1
        if (c.actual_return_date and c.actual_return_date > c.expected_return_date) or (
            c.status not in ("reconciled", "cancelled") and today > c.expected_return_date
        ):
            ws["delayed"] += 1

    active_challans = [c for c in all_challans if c.status not in ("reconciled", "cancelled", "draft")]
    predictions: List[Dict[str, Any]] = []

    for c in active_challans:
        rec = compute_challan_reconciliation(db, c)
        pending_qty = rec["totals"]["pending"]
        if pending_qty <= 0.001:
            continue

        ws = worker_stats.get(c.worker_id, {"total": 1, "active": 1, "delayed": 0})
        ontime_rate = max(0.3, 1.0 - (ws["delayed"] / max(1.0, ws["total"])))
        planned_lead = max(1.0, float((c.expected_return_date - c.dispatch_date).days))
        elapsed = max(0.0, float((today - c.dispatch_date).days))
        comp = _process_factor(c.process_type)

        features = np.array([[pending_qty, comp, ws["active"], ontime_rate, ws["delayed"], planned_lead, elapsed]])
        est_delay_days = float(reg.predict(features)[0])
        delay_prob = float(clf.predict_proba(features)[0][1])

        # Incorporate actual overdue days if already past expected return date
        actual_overdue = (today - c.expected_return_date).days
        if actual_overdue > 0:
            est_delay_days = max(est_delay_days, float(actual_overdue + 1))
            delay_prob = max(delay_prob, 0.85)

        predicted_date = c.expected_return_date + timedelta(days=max(0, int(round(est_delay_days))))
        if predicted_date < today:
            predicted_date = today + timedelta(days=1)

        if delay_prob >= 0.65 or actual_overdue >= 2:
            risk = "high"
        elif delay_prob >= 0.35 or actual_overdue > 0:
            risk = "moderate"
        else:
            risk = "low"

        factors: List[str] = []
        if actual_overdue > 0:
            factors.append(f"Already {actual_overdue} day(s) past expected return date")
        if ws["delayed"] > 0:
            factors.append(f"Worker has {int(ws['delayed'])} historical delayed job(s)")
        if pending_qty >= 100:
            factors.append(f"High pending volume ({pending_qty:.1f} {rec['unit']})")
        if ws["active"] >= 2:
            factors.append(f"Worker currently holds {int(ws['active'])} concurrent active jobs")
        if not factors:
            factors.append("Normal lead time and clean worker turnaround history")

        if risk == "high":
            action = "Escalate with job worker today; request partial lot dispatch or schedule site follow-up."
        elif risk == "moderate":
            action = "Send reminder via QR portal link 48 hours prior to deadline to confirm lot readiness."
        else:
            action = "On track; monitor standard QR return updates."

        open_disputes = (
            db.query(Dispute)
            .filter(Dispute.challan_id == c.id, Dispute.status.in_(["open", "under_review"]))
            .count()
        )

        if persist_logs:
            db.add(
                DelayPredictionLog(
                    workshop_id=workshop_id,
                    challan_id=c.id,
                    predicted_return_date=predicted_date,
                    delay_risk_category=risk,
                    delay_probability=round(delay_prob, 3),
                    contributing_factors_json=json.dumps(factors),
                    recommended_action=action,
                    model_version="rf-gbr-synthetic-v1",
                    is_synthetic_model=True,
                )
            )

        predictions.append(
            {
                "challan_id": c.id,
                "challan_number": c.challan_number,
                "worker_id": c.worker_id,
                "worker_name": c.worker.name if c.worker else "Unknown",
                "process_type": c.process_type,
                "dispatch_date": c.dispatch_date.isoformat(),
                "expected_return_date": c.expected_return_date.isoformat(),
                "predicted_completion_date": predicted_date.isoformat(),
                "estimated_delay_days": round(max(0.0, est_delay_days), 1),
                "delay_probability": round(delay_prob, 3),
                "delay_risk_category": risk,
                "pending_qty": pending_qty,
                "unit": rec["unit"],
                "open_disputes": open_disputes,
                "contributing_factors": factors,
                "recommended_action": action,
                "model_version": "rf-gbr-synthetic-v1",
                "is_synthetic_model": True,
            }
        )

    if persist_logs:
        db.commit()

    predictions.sort(key=lambda x: x["delay_probability"], reverse=True)
    return {
        "model_info": {
            "models": [engine_label],
            "is_synthetic_model": True,
            "training_samples": 420,
            "disclaimer": (
                "Predictions are generated by scikit-learn models trained on a documented synthetic "
                "MSME job-work dataset for development. Evaluate against real labelled workshop history "
                "before treating probabilities as calibrated SLA metrics."
            ),
        },
        "summary": {
            "evaluated_jobs": len(predictions),
            "high_risk": sum(1 for p in predictions if p["delay_risk_category"] == "high"),
            "moderate_risk": sum(1 for p in predictions if p["delay_risk_category"] == "moderate"),
            "low_risk": sum(1 for p in predictions if p["delay_risk_category"] == "low"),
        },
        "predictions": predictions,
    }
