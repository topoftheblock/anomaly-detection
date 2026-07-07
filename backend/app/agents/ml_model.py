"""Classical ML baseline for the Rule & ML Detector Agent.

An Isolation Forest trained on invoice feature vectors, used as a
statistical outlier detector that complements the deterministic rules
engine -- it can catch anomalies (e.g. an unusual combination of amount,
tax ratio and line-item count) that no single hard-coded rule covers.
"""

from __future__ import annotations

import os

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "isolation_forest.joblib")


def compute_features(doc, historical_avg: float | None) -> list[float]:
    line_items = doc.line_items or []
    num_items = len(line_items)
    tax_ratio = doc.tax_amount / doc.total_amount if doc.total_amount else 0.0
    discount_ratio = doc.discount_amount / doc.total_amount if doc.total_amount else 0.0
    deviation = (
        (doc.total_amount - historical_avg) / historical_avg
        if historical_avg and historical_avg > 0
        else 0.0
    )
    return [doc.total_amount, tax_ratio, discount_ratio, float(num_items), deviation]


class AnomalyMLModel:
    def __init__(self) -> None:
        self.model: IsolationForest | None = None

    def train(self, feature_rows: list[list[float]]) -> None:
        self.model = IsolationForest(
            n_estimators=200,
            contamination=0.12,
            random_state=42,
        )
        self.model.fit(np.array(feature_rows))
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)

    def load(self) -> bool:
        if os.path.exists(MODEL_PATH):
            self.model = joblib.load(MODEL_PATH)
            return True
        return False

    def score(self, doc, historical_avg: float | None) -> tuple[float, bool]:
        """Returns (anomaly_score in [0, 1], is_outlier)."""
        if self.model is None:
            raise RuntimeError("AnomalyMLModel used before train()/load()")

        x = np.array([compute_features(doc, historical_avg)])
        # decision_function: higher = more normal. Flip and squash to [0, 1].
        raw = self.model.decision_function(x)[0]
        score = 1 / (1 + np.exp(4 * raw))  # sigmoid, centered so raw=0 -> 0.5
        is_outlier = self.model.predict(x)[0] == -1
        return float(score), bool(is_outlier)


ml_model = AnomalyMLModel()


def build_feature_rows(docs: list, historical_avgs: dict[str, float]) -> list[list[float]]:
    return [compute_features(doc, historical_avgs.get(doc.vendor_name)) for doc in docs]
