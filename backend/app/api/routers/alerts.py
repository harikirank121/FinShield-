"""Fraud alert management and analyst investigation workflow APIs."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.database import get_db
from backend.app.models.entities import FraudAlert, InvestigationNote, Transaction, User
from backend.app.schemas.api import AlertUpdateRequest, InvestigationNoteCreate
from backend.app.services.audit_service import record_audit_log

router = APIRouter(prefix="/alerts", tags=["Alerts & Investigations"])


def _serialize_alert(alert: FraudAlert, include_notes: bool = False) -> Dict[str, Any]:
    tx = alert.transaction
    pred = alert.prediction
    data = {
        "id": str(alert.id),
        "alert_code": alert.alert_code,
        "severity": alert.severity,
        "status": alert.status,
        "assigned_to": str(alert.assigned_to) if alert.assigned_to else None,
        "assignee_name": alert.assignee.full_name if alert.assignee else None,
        "analyst_feedback": alert.analyst_feedback,
        "resolution_summary": alert.resolution_summary,
        "created_at": alert.created_at.isoformat(),
        "updated_at": alert.updated_at.isoformat(),
        "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
        "transaction": {
            "transaction_id": tx.transaction_id,
            "account_id": tx.account_id,
            "amount": float(tx.amount),
            "currency": tx.currency,
            "channel": tx.channel,
            "merchant_category": tx.merchant_category,
            "country": tx.country,
            "home_country": tx.home_country,
            "is_known_fraud": tx.is_known_fraud,
            "transaction_timestamp": tx.transaction_timestamp.isoformat(),
        }
        if tx
        else None,
        "prediction": {
            "risk_score": pred.risk_score,
            "risk_tier": pred.risk_tier,
            "ml_probability": pred.ml_probability,
            "rule_score": pred.rule_score,
            "triggered_rules": pred.triggered_rules,
            "top_risk_factors": pred.top_risk_factors,
            "explanation_summary": pred.explanation_summary,
        }
        if pred
        else None,
    }
    if include_notes:
        data["notes"] = [
            {
                "id": str(n.id),
                "author_id": str(n.author_id),
                "author_name": n.author.full_name if n.author else "Analyst",
                "note": n.note,
                "action_taken": n.action_taken,
                "created_at": n.created_at.isoformat(),
            }
            for n in sorted(alert.notes, key=lambda x: x.created_at, reverse=True)
        ]
    return data


@router.get("")
def list_alerts(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = (
        select(FraudAlert)
        .options(
            joinedload(FraudAlert.transaction),
            joinedload(FraudAlert.prediction),
            joinedload(FraudAlert.assignee),
        )
        .order_by(desc(FraudAlert.created_at))
    )
    count_stmt = select(func.count(FraudAlert.id))

    if status_filter:
        stmt = stmt.where(FraudAlert.status == status_filter.lower())
        count_stmt = count_stmt.where(FraudAlert.status == status_filter.lower())
    if severity:
        stmt = stmt.where(FraudAlert.severity == severity.lower())
        count_stmt = count_stmt.where(FraudAlert.severity == severity.lower())

    total = db.execute(count_stmt).scalar_one()
    items = db.execute(stmt.offset(offset).limit(limit)).scalars().all()
    return {"total": total, "items": [_serialize_alert(a) for a in items]}


@router.get("/{alert_id}")
def get_alert_detail(
    alert_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    alert = (
        db.execute(
            select(FraudAlert)
            .options(
                joinedload(FraudAlert.transaction),
                joinedload(FraudAlert.prediction),
                joinedload(FraudAlert.assignee),
                joinedload(FraudAlert.notes).joinedload(InvestigationNote.author),
            )
            .where(FraudAlert.id == alert_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return _serialize_alert(alert, include_notes=True)


@router.patch("/{alert_id}")
def update_alert(
    alert_id: UUID,
    payload: AlertUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    alert = (
        db.execute(
            select(FraudAlert)
            .options(joinedload(FraudAlert.transaction), joinedload(FraudAlert.prediction), joinedload(FraudAlert.assignee))
            .where(FraudAlert.id == alert_id)
        )
        .scalar_one_or_none()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")

    if payload.status:
        alert.status = payload.status
        if payload.status in {"confirmed_fraud", "false_positive", "dismissed"}:
            alert.resolved_at = datetime.now(timezone.utc)
    if payload.assigned_to is not None:
        alert.assigned_to = payload.assigned_to
    if payload.analyst_feedback:
        alert.analyst_feedback = payload.analyst_feedback
        # Only update transaction ground-truth label when an analyst explicitly confirms or clears
        if alert.transaction:
            if payload.analyst_feedback == "confirmed_fraud":
                alert.transaction.is_known_fraud = True
            elif payload.analyst_feedback == "false_positive":
                alert.transaction.is_known_fraud = False
    if payload.resolution_summary is not None:
        alert.resolution_summary = payload.resolution_summary

    alert.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)

    record_audit_log(
        db,
        action="alert_updated",
        resource_type="fraud_alert",
        resource_id=str(alert.id),
        user=current_user,
        details=payload.model_dump(exclude_none=True, mode="json"),
        ip_address=request.client.host if request.client else None,
    )
    return _serialize_alert(alert)


@router.post("/{alert_id}/notes", status_code=status.HTTP_201_CREATED)
def add_investigation_note(
    alert_id: UUID,
    payload: InvestigationNoteCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    alert = db.execute(select(FraudAlert).where(FraudAlert.id == alert_id)).scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")

    note = InvestigationNote(
        alert_id=alert.id,
        author_id=current_user.id,
        note=payload.note,
        action_taken=payload.action_taken,
    )
    if alert.status == "open":
        alert.status = "under_review"
    db.add(note)
    db.commit()
    db.refresh(note)

    record_audit_log(
        db,
        action="investigation_note_added",
        resource_type="fraud_alert",
        resource_id=str(alert.id),
        user=current_user,
        details={"action_taken": payload.action_taken},
        ip_address=request.client.host if request.client else None,
    )
    return {
        "id": str(note.id),
        "alert_id": str(note.alert_id),
        "author_name": current_user.full_name,
        "note": note.note,
        "action_taken": note.action_taken,
        "created_at": note.created_at.isoformat(),
    }
