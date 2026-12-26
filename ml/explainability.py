"""Explainability utilities for FinShield risk predictions."""

from typing import Any, Dict, List

import numpy as np

FEATURE_LABELS: Dict[str, str] = {
    "amount_log": "Transaction Amount (Log Scale)",
    "amount_to_avg_ratio": "Amount vs. Account Average Ratio",
    "tx_count_1h": "1-Hour Transaction Velocity",
    "tx_count_24h": "24-Hour Transaction Count",
    "tx_amount_24h": "24-Hour Cumulative Spend",
    "time_since_last_tx_sec": "Time Since Previous Transaction",
    "is_night_tx": "Late-Night Transaction Window",
    "is_weekend": "Weekend Activity",
    "country_mismatch": "Cross-Border Country Mismatch",
    "new_device_flag": "Unrecognized Device Usage",
    "balance_drain_ratio": "Account Balance Drain Ratio",
    "channel_risk_index": "Channel Risk Exposure",
    "merchant_risk_index": "Merchant Category Risk Exposure",
}


def explain_prediction(
    features: Dict[str, float],
    feature_columns: List[str],
    model_bundle: Dict[str, Any] | None = None,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Compute top contributing features for an individual transaction prediction.
    Uses exact linear contributions for LogisticRegression or importance-weighted
    z-score deviations for tree ensembles.
    """
    stats = (model_bundle or {}).get("feature_stats", {})
    importances = (model_bundle or {}).get("feature_importances", {})
    coefs = (model_bundle or {}).get("linear_coefs", {})

    factors: List[Dict[str, Any]] = []
    for col in feature_columns:
        val = float(features.get(col, 0.0))
        mean = float(stats.get(col, {}).get("mean", 0.0))
        std = float(stats.get(col, {}).get("std", 1.0)) or 1.0
        z_score = (val - mean) / std

        if col in coefs:
            contribution = float(coefs[col]) * z_score
            impact = abs(contribution)
            direction = "increases_risk" if contribution >= 0 else "decreases_risk"
        else:
            imp = float(importances.get(col, 1.0 / max(len(feature_columns), 1)))
            # Positive deviations on risk-oriented features increase risk
            signed = -z_score if col == "time_since_last_tx_sec" else z_score
            contribution = imp * signed
            impact = abs(contribution)
            direction = "increases_risk" if contribution >= 0 else "decreases_risk"

        factors.append(
            {
                "feature": col,
                "label": FEATURE_LABELS.get(col, col),
                "value": round(val, 4),
                "z_score": round(z_score, 3),
                "contribution": round(contribution, 4),
                "impact": round(impact, 4),
                "direction": direction,
            }
        )

    factors.sort(key=lambda x: x["impact"], reverse=True)
    return factors[:top_k]
