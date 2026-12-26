"""Schema validation, missing value imputation, and lineage tracking for transactions."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field, field_validator

ALLOWED_TX_TYPES = {"CARD_PURCHASE", "TRANSFER", "CASH_OUT", "PAYMENT", "WIRE", "DEBIT", "CASH_IN"}
ALLOWED_CHANNELS = {"web", "mobile", "pos", "atm", "api"}


class ValidatedTransaction(BaseModel):
    """Canonical validated transaction schema."""

    transaction_id: str = Field(..., min_length=3, max_length=100)
    account_id: str = Field(..., min_length=2, max_length=80)
    counterparty_id: Optional[str] = Field(default=None, max_length=80)
    amount: Decimal = Field(..., gt=0, le=Decimal("100000000"))
    currency: str = Field(default="USD", min_length=3, max_length=10)
    transaction_type: str = Field(default="CARD_PURCHASE")
    channel: str = Field(default="web")
    merchant_id: Optional[str] = Field(default=None, max_length=80)
    merchant_category: str = Field(default="general", max_length=60)
    country: str = Field(default="US", min_length=2, max_length=10)
    home_country: str = Field(default="US", min_length=2, max_length=10)
    device_id: Optional[str] = Field(default=None, max_length=100)
    ip_address: Optional[str] = Field(default=None, max_length=45)
    account_balance_before: Optional[Decimal] = Field(default=None, ge=0)
    account_balance_after: Optional[Decimal] = Field(default=None, ge=0)
    is_known_fraud: Optional[bool] = Field(default=None)
    data_source: str = Field(default="synthetic", max_length=40)
    transaction_timestamp: datetime

    @field_validator("transaction_id", "account_id", mode="before")
    @classmethod
    def strip_required(cls, v: Any) -> str:
        if v is None or str(v).strip() == "":
            raise ValueError("Field cannot be empty")
        return str(v).strip()

    @field_validator("currency", "country", "home_country", mode="before")
    @classmethod
    def upper_code(cls, v: Any) -> str:
        if v is None or str(v).strip() == "":
            return ""
        return str(v).strip().upper()

    @field_validator("transaction_type", mode="before")
    @classmethod
    def normalize_tx_type(cls, v: Any) -> str:
        val = str(v or "CARD_PURCHASE").strip().upper().replace("-", "_")
        if val not in ALLOWED_TX_TYPES:
            raise ValueError(f"Unsupported transaction_type '{val}'")
        return val

    @field_validator("channel", mode="before")
    @classmethod
    def normalize_channel(cls, v: Any) -> str:
        val = str(v or "web").strip().lower()
        if val not in ALLOWED_CHANNELS:
            raise ValueError(f"Unsupported channel '{val}'")
        return val

    @field_validator("transaction_timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, v: Any) -> datetime:
        if isinstance(v, datetime):
            return v.astimezone(timezone.utc) if v.tzinfo else v.replace(tzinfo=timezone.utc)
        if isinstance(v, str) and v.strip():
            dt = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        raise ValueError("Invalid or missing transaction_timestamp")


def validate_and_impute_transaction(
    raw: Dict[str, Any],
) -> Tuple[Optional[Dict[str, Any]], List[str], Optional[str]]:
    """
    Clean missing non-critical values deterministically and validate schema.
    Returns: (cleaned_dict_or_None, imputed_fields_list, error_message_or_None)
    """
    if not isinstance(raw, dict):
        return None, [], "Payload must be a JSON object/dictionary"

    cleaned = dict(raw)
    imputed_fields: List[str] = []

    defaults = {
        "currency": "USD",
        "transaction_type": "CARD_PURCHASE",
        "channel": "web",
        "merchant_category": "general",
        "country": cleaned.get("home_country") or "US",
        "home_country": cleaned.get("country") or "US",
        "data_source": "stream",
    }
    for key, default_val in defaults.items():
        val = cleaned.get(key)
        if val is None or (isinstance(val, str) and val.strip() == ""):
            cleaned[key] = default_val
            imputed_fields.append(key)

    # Numeric balance imputation if missing
    if cleaned.get("account_balance_before") is not None and cleaned.get("account_balance_after") is None:
        try:
            amt = Decimal(str(cleaned["amount"]))
            bal_before = Decimal(str(cleaned["account_balance_before"]))
            cleaned["account_balance_after"] = max(bal_before - amt, Decimal("0"))
            imputed_fields.append("account_balance_after")
        except Exception:
            pass

    try:
        model = ValidatedTransaction(**cleaned)
        return model.model_dump(), imputed_fields, None
    except Exception as exc:
        return None, imputed_fields, str(exc)
