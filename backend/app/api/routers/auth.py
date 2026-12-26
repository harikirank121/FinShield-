"""Authentication endpoints (login, registration, current profile)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.database import get_db
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.models.entities import User
from backend.app.schemas.api import LoginRequest, RegisterRequest, TokenResponse, UserOut
from backend.app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    token = create_access_token(subject=str(user.id), role=user.role, email=user.email)
    record_audit_log(
        db,
        action="user_login",
        resource_type="user",
        resource_id=str(user.id),
        user=user,
        ip_address=request.client.host if request.client else None,
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    email_norm = payload.email.lower()
    if db.execute(select(User).where(User.email == email_norm)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    role = payload.role if payload.role in {"admin", "analyst", "viewer"} else "viewer"
    user = User(
        email=email_norm,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit_log(
        db,
        action="user_created",
        resource_type="user",
        resource_id=str(user.id),
        user=admin,
        details={"created_email": user.email, "role": user.role},
        ip_address=request.client.host if request.client else None,
    )
    return user


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
