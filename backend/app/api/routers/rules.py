"""Configurable fraud detection rules management API."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.database import get_db
from backend.app.models.entities import FraudRule, User
from backend.app.schemas.api import FraudRuleCreate, FraudRuleUpdate
from backend.app.services.audit_service import record_audit_log

router = APIRouter(prefix="/rules", tags=["Fraud Rules"])


def _serialize_rule(r: FraudRule) -> dict:
    return {
        "id": str(r.id),
        "rule_code": r.rule_code,
        "name": r.name,
        "description": r.description,
        "condition_field": r.condition_field,
        "operator": r.operator,
        "threshold_value": r.threshold_value,
        "risk_weight": r.risk_weight,
        "severity": r.severity,
        "is_active": r.is_active,
        "updated_at": r.updated_at.isoformat(),
    }


@router.get("")
def list_rules(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = db.execute(select(FraudRule).order_by(FraudRule.rule_code)).scalars().all()
    return [_serialize_rule(r) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: FraudRuleCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if db.execute(select(FraudRule).where(FraudRule.rule_code == payload.rule_code)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Rule code already exists")

    rule = FraudRule(**payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    record_audit_log(
        db,
        action="rule_created",
        resource_type="fraud_rule",
        resource_id=rule.rule_code,
        user=current_user,
        details=payload.model_dump(),
        ip_address=request.client.host if request.client else None,
    )
    return _serialize_rule(rule)


@router.patch("/{rule_id}")
def update_rule(
    rule_id: UUID,
    payload: FraudRuleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    rule = db.execute(select(FraudRule).where(FraudRule.id == rule_id)).scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")

    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(rule, k, v)
    db.commit()
    db.refresh(rule)
    record_audit_log(
        db,
        action="rule_updated",
        resource_type="fraud_rule",
        resource_id=rule.rule_code,
        user=current_user,
        details=payload.model_dump(exclude_none=True),
        ip_address=request.client.host if request.client else None,
    )
    return _serialize_rule(rule)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    rule_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    rule = db.execute(select(FraudRule).where(FraudRule.id == rule_id)).scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    code = rule.rule_code
    db.delete(rule)
    db.commit()
    record_audit_log(
        db,
        action="rule_deleted",
        resource_type="fraud_rule",
        resource_id=code,
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
