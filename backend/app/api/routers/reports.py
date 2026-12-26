"""Report generation and downloadable CSV/JSON export endpoints."""

import csv
import io
import json
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.entities import FraudAlert, FraudPrediction, Transaction, User
from backend.app.services.audit_service import record_audit_log

router = APIRouter(prefix="/reports", tags=["Reports"])


def _query_report_rows(db: Session, risk_tier: Optional[str] = None, limit: int = 1000):
    stmt = (
        select(Transaction, FraudPrediction, FraudAlert)
        .join(FraudPrediction, FraudPrediction.transaction_pk == Transaction.id)
        .outerjoin(FraudAlert, FraudAlert.transaction_pk == Transaction.id)
        .order_by(desc(Transaction.transaction_timestamp))
        .limit(limit)
    )
    if risk_tier and risk_tier.lower() in {"low", "medium", "high"}:
        stmt = stmt.where(FraudPrediction.risk_tier == risk_tier.lower())
    return db.execute(stmt).all()


@router.get("/summary")
def get_report_summary(
    risk_tier: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = _query_report_rows(db, risk_tier=risk_tier, limit=2000)
    total_amount = sum(float(tx.amount) for tx, _, _ in rows)
    avg_score = sum(pred.risk_score for _, pred, _ in rows) / len(rows) if rows else 0.0
    by_tier = {"low": 0, "medium": 0, "high": 0}
    by_alert_status = {}
    for _, pred, alert in rows:
        by_tier[pred.risk_tier] = by_tier.get(pred.risk_tier, 0) + 1
        if alert:
            by_alert_status[alert.status] = by_alert_status.get(alert.status, 0) + 1

    return {
        "record_count": len(rows),
        "total_amount_usd": round(total_amount, 2),
        "average_risk_score": round(avg_score, 2),
        "tier_breakdown": by_tier,
        "alert_status_breakdown": by_alert_status,
        "preview_rows": [
            {
                "transaction_id": tx.transaction_id,
                "account_id": tx.account_id,
                "amount": float(tx.amount),
                "currency": tx.currency,
                "channel": tx.channel,
                "merchant_category": tx.merchant_category,
                "country": tx.country,
                "risk_score": pred.risk_score,
                "risk_tier": pred.risk_tier,
                "alert_code": alert.alert_code if alert else None,
                "alert_status": alert.status if alert else None,
                "analyst_feedback": alert.analyst_feedback if alert else None,
                "timestamp": tx.transaction_timestamp.isoformat(),
            }
            for tx, pred, alert in rows[:25]
        ],
    }


@router.get("/export")
def export_report(
    request: Request,
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    risk_tier: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = _query_report_rows(db, risk_tier=risk_tier, limit=5000)
    records = [
        {
            "transaction_id": tx.transaction_id,
            "account_id": tx.account_id,
            "amount": float(tx.amount),
            "currency": tx.currency,
            "transaction_type": tx.transaction_type,
            "channel": tx.channel,
            "merchant_category": tx.merchant_category,
            "country": tx.country,
            "home_country": tx.home_country,
            "risk_score": pred.risk_score,
            "risk_tier": pred.risk_tier,
            "ml_probability": pred.ml_probability,
            "rule_score": pred.rule_score,
            "alert_code": alert.alert_code if alert else "",
            "alert_status": alert.status if alert else "",
            "analyst_feedback": alert.analyst_feedback if alert else "",
            "is_known_fraud": tx.is_known_fraud,
            "transaction_timestamp": tx.transaction_timestamp.isoformat(),
        }
        for tx, pred, alert in rows
    ]

    record_audit_log(
        db,
        action="report_exported",
        resource_type="report",
        user=current_user,
        details={"format": format, "risk_tier": risk_tier, "rows": len(records)},
        ip_address=request.client.host if request.client else None,
    )

    if format == "json":
        return Response(
            content=json.dumps(records, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=finshield_risk_report.json"},
        )

    output = io.StringIO()
    fieldnames = list(records[0].keys()) if records else ["transaction_id", "risk_score", "risk_tier"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(records)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=finshield_risk_report.csv"},
    )
