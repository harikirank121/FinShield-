"""Live dashboard analytics and risk distribution endpoints computed from PostgreSQL."""

from collections import Counter, defaultdict
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.entities import FraudAlert, FraudPrediction, Transaction, User

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def get_overview_analytics(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    total_tx = db.execute(select(func.count(Transaction.id))).scalar_one()
    total_volume = float(db.execute(select(func.coalesce(func.sum(Transaction.amount), 0))).scalar_one())
    avg_risk = float(db.execute(select(func.coalesce(func.avg(FraudPrediction.risk_score), 0.0))).scalar_one())

    tier_rows = db.execute(
        select(FraudPrediction.risk_tier, func.count(FraudPrediction.id)).group_by(FraudPrediction.risk_tier)
    ).all()
    tier_counts = {"low": 0, "medium": 0, "high": 0}
    for tier, cnt in tier_rows:
        if tier in tier_counts:
            tier_counts[tier] = cnt

    flagged_count = tier_counts["medium"] + tier_counts["high"]
    open_alerts = db.execute(
        select(func.count(FraudAlert.id)).where(FraudAlert.status.in_(["open", "under_review", "escalated"]))
    ).scalar_one()
    confirmed_fraud_alerts = db.execute(
        select(func.count(FraudAlert.id)).where(FraudAlert.status == "confirmed_fraud")
    ).scalar_one()

    # Recent transactions for live time-series aggregation (last 500)
    recent = (
        db.execute(
            select(Transaction)
            .options(joinedload(Transaction.prediction))
            .order_by(desc(Transaction.transaction_timestamp))
            .limit(500)
        )
        .scalars()
        .all()
    )
    hourly_buckets: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"bucket": "", "total": 0, "flagged": 0, "volume": 0.0, "risk_sum": 0.0}
    )
    for tx in reversed(recent):
        bucket = tx.transaction_timestamp.strftime("%m-%d %H:00")
        entry = hourly_buckets[bucket]
        entry["bucket"] = bucket
        entry["total"] += 1
        entry["volume"] += float(tx.amount)
        if tx.prediction:
            entry["risk_sum"] += tx.prediction.risk_score
            if tx.prediction.risk_tier in {"medium", "high"}:
                entry["flagged"] += 1

    time_series = []
    for _, b in list(hourly_buckets.items())[-24:]:
        time_series.append(
            {
                "bucket": b["bucket"],
                "total": b["total"],
                "flagged": b["flagged"],
                "volume": round(b["volume"], 2),
                "avg_risk": round(b["risk_sum"] / b["total"], 1) if b["total"] else 0.0,
            }
        )

    recent_alerts = (
        db.execute(
            select(FraudAlert)
            .options(joinedload(FraudAlert.transaction), joinedload(FraudAlert.prediction))
            .order_by(desc(FraudAlert.created_at))
            .limit(6)
        )
        .scalars()
        .all()
    )

    return {
        "kpis": {
            "total_transactions": total_tx,
            "total_volume_usd": round(total_volume, 2),
            "flagged_transactions": flagged_count,
            "high_risk_transactions": tier_counts["high"],
            "open_alerts": open_alerts,
            "confirmed_fraud_alerts": confirmed_fraud_alerts,
            "avg_risk_score": round(avg_risk, 2),
            "flagged_rate_pct": round((flagged_count / total_tx) * 100.0, 2) if total_tx else 0.0,
        },
        "tier_distribution": [
            {"tier": "Low", "count": tier_counts["low"]},
            {"tier": "Medium", "count": tier_counts["medium"]},
            {"tier": "High", "count": tier_counts["high"]},
        ],
        "time_series": time_series,
        "recent_alerts": [
            {
                "id": str(a.id),
                "alert_code": a.alert_code,
                "severity": a.severity,
                "status": a.status,
                "transaction_id": a.transaction.transaction_id if a.transaction else None,
                "amount": float(a.transaction.amount) if a.transaction else 0.0,
                "risk_score": a.prediction.risk_score if a.prediction else 0.0,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_alerts
        ],
    }


@router.get("/risk-distribution")
def get_risk_distribution(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        db.execute(
            select(Transaction, FraudPrediction)
            .join(FraudPrediction, FraudPrediction.transaction_pk == Transaction.id)
        )
        .all()
    )

    # 10-point score histogram (0-10 .. 90-100)
    buckets = [{"range": f"{i*10}-{i*10+10}", "count": 0} for i in range(10)]
    channel_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"channel": "", "count": 0, "flagged": 0, "risk_sum": 0.0})
    category_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"category": "", "count": 0, "flagged": 0, "risk_sum": 0.0})
    rule_hits: Counter = Counter()

    for tx, pred in rows:
        idx = min(int(pred.risk_score // 10), 9)
        buckets[idx]["count"] += 1

        ch = channel_stats[tx.channel]
        ch["channel"] = tx.channel
        ch["count"] += 1
        ch["risk_sum"] += pred.risk_score
        if pred.risk_tier in {"medium", "high"}:
            ch["flagged"] += 1

        cat = category_stats[tx.merchant_category]
        cat["category"] = tx.merchant_category
        cat["count"] += 1
        cat["risk_sum"] += pred.risk_score
        if pred.risk_tier in {"medium", "high"}:
            cat["flagged"] += 1

        for r in pred.triggered_rules or []:
            rule_hits[r.get("name", r.get("rule_code", "Unknown"))] += 1

    return {
        "score_histogram": buckets,
        "by_channel": [
            {
                "channel": v["channel"],
                "count": v["count"],
                "flagged": v["flagged"],
                "avg_risk": round(v["risk_sum"] / v["count"], 2) if v["count"] else 0.0,
            }
            for v in sorted(channel_stats.values(), key=lambda x: x["avg_risk"], reverse=True)
        ],
        "by_merchant_category": [
            {
                "category": v["category"],
                "count": v["count"],
                "flagged": v["flagged"],
                "avg_risk": round(v["risk_sum"] / v["count"], 2) if v["count"] else 0.0,
            }
            for v in sorted(category_stats.values(), key=lambda x: x["avg_risk"], reverse=True)
        ],
        "top_triggered_rules": [
            {"rule": name, "hits": count} for name, count in rule_hits.most_common(10)
        ],
    }
