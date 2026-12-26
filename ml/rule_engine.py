"""Configurable fraud rule evaluation engine."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, List


@dataclass
class RuleDefinition:
    rule_code: str
    name: str
    description: str
    condition_field: str
    operator: str  # gt | gte | lt | lte | eq | in
    threshold_value: str
    risk_weight: int
    severity: str
    is_active: bool = True


DEFAULT_RULES: List[RuleDefinition] = [
    RuleDefinition(
        rule_code="HIGH_AMOUNT_SINGLE",
        name="High-Value Transaction",
        description="Single transaction amount exceeds $5,000 threshold.",
        condition_field="amount",
        operator="gt",
        threshold_value="5000",
        risk_weight=25,
        severity="medium",
    ),
    RuleDefinition(
        rule_code="EXTREME_AMOUNT_SPIKE",
        name="Extreme Amount Deviation",
        description="Transaction amount is more than 6x the account historical average.",
        condition_field="amount_to_avg_ratio",
        operator="gt",
        threshold_value="6.0",
        risk_weight=25,
        severity="high",
    ),
    RuleDefinition(
        rule_code="VELOCITY_1H_BURST",
        name="1-Hour Velocity Burst",
        description="More than 4 transactions within a 1-hour sliding window.",
        condition_field="tx_count_1h",
        operator="gte",
        threshold_value="4",
        risk_weight=20,
        severity="high",
    ),
    RuleDefinition(
        rule_code="CROSS_BORDER_MISMATCH",
        name="Cross-Border Geo Mismatch",
        description="Transaction country differs from account home country.",
        condition_field="country_mismatch",
        operator="eq",
        threshold_value="1",
        risk_weight=15,
        severity="medium",
    ),
    RuleDefinition(
        rule_code="NEW_DEVICE_DETECTED",
        name="Unrecognized Device Fingerprint",
        description="Transaction initiated from a previously unseen device.",
        condition_field="new_device_flag",
        operator="eq",
        threshold_value="1",
        risk_weight=15,
        severity="medium",
    ),
    RuleDefinition(
        rule_code="RAPID_BALANCE_DRAIN",
        name="Rapid Account Balance Drain",
        description="Single transaction drains 85% or more of available account balance.",
        condition_field="balance_drain_ratio",
        operator="gte",
        threshold_value="0.85",
        risk_weight=30,
        severity="high",
    ),
    RuleDefinition(
        rule_code="HIGH_RISK_MERCHANT",
        name="High-Risk Merchant Category",
        description="Merchant category carries elevated fraud exposure (e.g., crypto/wire).",
        condition_field="merchant_risk_index",
        operator="gte",
        threshold_value="0.80",
        risk_weight=15,
        severity="medium",
    ),
]


def _evaluate_condition(actual: Any, operator: str, threshold_raw: str) -> bool:
    if actual is None:
        return False
    op = operator.lower()
    if op == "in":
        allowed = [item.strip().lower() for item in threshold_raw.split(",")]
        return str(actual).strip().lower() in allowed

    try:
        actual_num = float(actual)
        thresh_num = float(threshold_raw)
        if op == "gt":
            return actual_num > thresh_num
        if op == "gte":
            return actual_num >= thresh_num
        if op == "lt":
            return actual_num < thresh_num
        if op == "lte":
            return actual_num <= thresh_num
        if op == "eq":
            return actual_num == thresh_num
    except (TypeError, ValueError):
        if op == "eq":
            return str(actual).strip().lower() == threshold_raw.strip().lower()
    return False


def evaluate_rules(
    transaction_data: Dict[str, Any],
    features: Dict[str, float],
    rules: List[RuleDefinition] | None = None,
) -> Dict[str, Any]:
    """Evaluate active rules against transaction + engineered features."""
    active_rules = [r for r in (rules or DEFAULT_RULES) if r.is_active]
    combined_context = {**transaction_data, **features}

    triggered: List[Dict[str, Any]] = []
    total_weight = 0

    for rule in active_rules:
        actual_val = combined_context.get(rule.condition_field)
        if _evaluate_condition(actual_val, rule.operator, rule.threshold_value):
            total_weight += rule.risk_weight
            safe_actual = float(actual_val) if isinstance(actual_val, Decimal) else actual_val
            triggered.append(
                {
                    "rule_code": rule.rule_code,
                    "name": rule.name,
                    "severity": rule.severity,
                    "risk_weight": rule.risk_weight,
                    "field": rule.condition_field,
                    "actual_value": safe_actual,
                    "threshold": f"{rule.operator} {rule.threshold_value}",
                    "description": rule.description,
                }
            )

    rule_score = min(float(total_weight), 100.0)
    return {
        "rule_score": round(rule_score, 2),
        "triggered_rules": triggered,
    }
