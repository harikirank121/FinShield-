"""User management and audit log endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.database import get_db
from backend.app.models.entities import AuditLog, User
from backend.app.schemas.api import RoleUpdateRequest, UserOut
from backend.app.services.audit_service import record_audit_log

router = APIRouter(tags=["Administration"])


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "analyst")),
):
    return db.execute(select(User).order_by(User.created_at)).scalars().all()


@router.patch("/users/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: UUID,
    payload: RoleUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.role = payload.role
    db.commit()
    db.refresh(user)
    record_audit_log(
        db,
        action="user_role_updated",
        resource_type="user",
        resource_id=str(user.id),
        user=admin,
        details={"role": payload.role},
        ip_address=request.client.host if request.client else None,
    )
    return user


@router.get("/audit-logs")
def list_audit_logs(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "analyst")),
):
    rows = db.execute(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(100)).scalars().all()
    return [
        {
            "id": str(a.id),
            "user_email": a.user_email,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "details": a.details,
            "ip_address": a.ip_address,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]
