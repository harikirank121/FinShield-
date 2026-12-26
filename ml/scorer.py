"""Unified 0-100 hybrid fraud risk scoring combining ML probabilities and configurable rules."""

from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd

from ml.explainability import explain_prediction
from ml.features import FEATURE_COLUMNS
from ml.rule_engine import RuleDefinition, evaluate_rules


def classify_risk_tier(risk_score: float, medium_threshold: float = 40.0, high_threshold: float = 70.0) -> str:
    if risk_score >= high_threshold:
        return "high"
    if risk_score >= medium_threshold:
        return "medium"
    return "low"


class HybridRiskScorer:
    """Loads an active Scikit-learn model bundle and scores transactions with rules + ML."""

    def __init__(self, artifact_path: Optional[str] = None):
        self.model_bundle: Optional[Dict[str, Any]] = None
        if artifact_path and Path(artifact_path).exists():
            self.model_bundle = joblib.load(artifact_path)

    def _predict_ml_probability(self, features: Dict[str, float]) -> float:
        if not self.model_bundle:
            # Cold-start heuristic fallback prior to initial model training
            score = 0.05
            score += min(features.get("amount_to_avg_ratio", 1.0) / 20.0, 0.25)
            score += 0.20 * features.get("country_mismatch", 0)
            score += 0.15 * features.get("new_device_flag", 0)
            score += 0.20 * features.get("balance_drain_ratio", 0.0)
            score += min(features.get("tx_count_1h", 0) * 0.05, 0.20)
            return round(min(max(score, 0.0), 0.99), 4)

        cols = self.model_bundle["feature_columns"]
        row_df = pd.DataFrame([[features.get(c, 0.0) for c in cols]], columns=cols)
        X_proc = self.model_bundle["preprocessor"].transform(row_df)
        prob = float(self.model_bundle["classifier"].predict_proba(X_proc)[0, 1])
        return round(min(max(prob, 0.0), 1.0), 4)

    def score_transaction(
        self,
        transaction_data: Dict[str, Any],
        features: Dict[str, float],
        rules: Optional[List[RuleDefinition]] = None,
        medium_threshold: float = 40.0,
        high_threshold: float = 70.0,
    ) -> Dict[str, Any]:
        ml_prob = self._predict_ml_probability(features)
        rule_result = evaluate_rules(transaction_data, features, rules=rules)
        rule_score = rule_result["rule_score"]

        # Blend: 65% ML probability (scaled 0-100) + 35% rule score, boosted if critical rules fire
        ml_component = ml_prob * 100.0
        blended = (0.65 * ml_component) + (0.35 * rule_score)
        if rule_score >= 50.0 and ml_component >= 50.0:
            blended = max(blended, (ml_component + rule_score) / 2.0 + 5.0)
        risk_score = round(min(max(blended, 0.0), 100.0), 2)

        tier = classify_risk_tier(risk_score, medium_threshold=medium_threshold, high_threshold=high_threshold)
        top_factors = explain_prediction(
            features=features,
            feature_columns=FEATURE_COLUMNS,
            model_bundle=self.model_bundle,
            top_k=5,
        )

        triggered_names = [r["name"] for r in rule_result["triggered_rules"]]
        top_driver_labels = [
            f["label"] for f in top_factors[:2] if f["direction"] == "increases_risk"
        ]
        summary_parts = [
            f"Classified as {tier.upper()} risk ({risk_score:.1f}/100) for analyst review (not confirmed fraud)."
        ]
        if triggered_names:
            summary_parts.append(f"Triggered rules: {', '.join(triggered_names)}.")
        if top_driver_labels:
            summary_parts.append(f"Key ML drivers: {', '.join(top_driver_labels)}.")

        return {
            "ml_probability": ml_prob,
            "rule_score": rule_score,
            "risk_score": risk_score,
            "risk_tier": tier,
            "triggered_rules": rule_result["triggered_rules"],
            "top_risk_factors": top_factors,
            "explanation_summary": " ".join(summary_parts),
        }
