"""Tests for configurable rule engine, explainability, and 0-100 hybrid risk scoring."""

from ml.rule_engine import DEFAULT_RULES, evaluate_rules
from ml.scorer import HybridRiskScorer, classify_risk_tier


def test_rule_engine_triggers_on_suspicious_signals():
    tx = {"amount": 8500.0, "channel": "api"}
    features = {
        "amount_to_avg_ratio": 12.0,
        "tx_count_1h": 5,
        "country_mismatch": 1,
        "new_device_flag": 1,
        "balance_drain_ratio": 0.92,
        "merchant_risk_index": 0.90,
    }
    result = evaluate_rules(tx, features, rules=DEFAULT_RULES)
    assert result["rule_score"] == 100.0
    assert len(result["triggered_rules"]) >= 5


def test_hybrid_risk_scorer_bounds_and_explainability():
    scorer = HybridRiskScorer(artifact_path=None)
    tx = {"amount": 9200.0, "channel": "api"}
    features = {
        "amount_log": 9.12,
        "amount_to_avg_ratio": 14.0,
        "tx_count_1h": 4,
        "tx_count_24h": 6,
        "tx_amount_24h": 14000.0,
        "time_since_last_tx_sec": 30.0,
        "is_night_tx": 1,
        "is_weekend": 0,
        "country_mismatch": 1,
        "new_device_flag": 1,
        "balance_drain_ratio": 0.95,
        "channel_risk_index": 0.70,
        "merchant_risk_index": 0.90,
    }
    out = scorer.score_transaction(tx, features)
    assert 0.0 <= out["risk_score"] <= 100.0
    assert out["risk_tier"] == "high"
    assert len(out["top_risk_factors"]) == 5
    assert "not confirmed fraud" in out["explanation_summary"].lower()
    assert classify_risk_tier(25.0) == "low"
    assert classify_risk_tier(55.0) == "medium"
    assert classify_risk_tier(82.0) == "high"
