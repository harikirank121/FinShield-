"""Pydantic v2 request and response schemas for FinShield REST APIs."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


# --- Auth & Users ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8)
    role: str = Field(default="viewer")


class UserOut(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RoleUpdateRequest(BaseModel):
    role: str = Field(..., pattern="^(admin|analyst|viewer)$")


# --- Transactions & Predictions ---
class TransactionIngestRequest(BaseModel):
    transaction_id: Optional[str] = None
    account_id: str = Field(..., min_length=2)
    counterparty_id: Optional[str] = None
    amount: float = Field(..., gt=0)
    currency: str = Field(default="USD")
    transaction_type: str = Field(default="CARD_PURCHASE")
    channel: str = Field(default="web")
    merchant_id: Optional[str] = None
    merchant_category: str = Field(default="ecommerce")
    country: str = Field(default="US")
    home_country: str = Field(default="US")
    device_id: Optional[str] = None
    ip_address: Optional[str] = None
    account_balance_before: Optional[float] = None
    account_balance_after: Optional[float] = None
    is_known_fraud: Optional[bool] = None
    transaction_timestamp: Optional[datetime] = None


class SimulateStreamRequest(BaseModel):
    count: int = Field(default=15, ge=1, le=200)
    fraud_rate: float = Field(default=0.12, ge=0.0, le=0.5)
    inject_invalid_count: int = Field(default=0, ge=0, le=20)


# --- Alerts & Investigations ---
class AlertUpdateRequest(BaseModel):
    status: Optional[str] = Field(
        default=None,
        pattern="^(open|under_review|confirmed_fraud|false_positive|escalated|dismissed)$",
    )
    assigned_to: Optional[UUID] = None
    analyst_feedback: Optional[str] = Field(
        default=None,
        pattern="^(confirmed_fraud|false_positive|uncertain)$",
    )
    resolution_summary: Optional[str] = None


class InvestigationNoteCreate(BaseModel):
    note: str = Field(..., min_length=2, max_length=2000)
    action_taken: str = Field(default="comment", max_length=40)


# --- Datasets ---
class SyntheticDatasetRequest(BaseModel):
    name: str = Field(default="Synthetic Financial Batch", min_length=3, max_length=150)
    count: int = Field(default=250, ge=20, le=5000)
    fraud_rate: float = Field(default=0.08, ge=0.01, le=0.4)
    seed: int = Field(default=101)
    inject_invalid_count: int = Field(default=2, ge=0, le=50)


# --- ML Models ---
class TrainModelRequest(BaseModel):
    algorithm: str = Field(default="random_forest", pattern="^(random_forest|logistic_regression|gradient_boosting)$")
    use_smote: bool = Field(default=True)
    test_size: float = Field(default=0.25, ge=0.15, le=0.4)
    activate: bool = Field(default=True)
    dataset_id: Optional[UUID] = None


# --- Fraud Rules ---
class FraudRuleCreate(BaseModel):
    rule_code: str = Field(..., min_length=3, max_length=60)
    name: str = Field(..., min_length=3, max_length=120)
    description: str = Field(..., min_length=5)
    condition_field: str = Field(..., min_length=2, max_length=80)
    operator: str = Field(..., pattern="^(gt|gte|lt|lte|eq|in)$")
    threshold_value: str = Field(..., min_length=1, max_length=80)
    risk_weight: int = Field(..., ge=1, le=100)
    severity: str = Field(..., pattern="^(low|medium|high)$")
    is_active: bool = True


class FraudRuleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    threshold_value: Optional[str] = None
    risk_weight: Optional[int] = Field(default=None, ge=1, le=100)
    severity: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    is_active: Optional[bool] = None


# --- DLQ Replay ---
class DlqRetryRequest(BaseModel):
    patched_payload: Optional[Dict[str, Any]] = None
