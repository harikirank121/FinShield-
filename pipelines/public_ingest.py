"""Public financial dataset ingestion adapters (Standard CSV, PaySim, ULB Credit Card)."""

import io
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import pandas as pd


def parse_public_csv_records(
    csv_bytes: bytes,
    max_rows: int = 5000,
) -> List[Dict[str, Any]]:
    """
    Auto-detect public CSV schema (FinShield canonical, PaySim, or ULB Credit Card)
    and normalize into FinShield transaction payload dictionaries.
    """
    df = pd.read_csv(io.BytesIO(csv_bytes), nrows=max_rows)
    cols = set(df.columns)
    records: List[Dict[str, Any]] = []
    base_time = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    if {"transaction_id", "account_id", "amount"}.issubset(cols):
        # Canonical FinShield CSV
        for row in df.to_dict(orient="records"):
            cleaned = {k: (None if pd.isna(v) else v) for k, v in row.items()}
            cleaned.setdefault("data_source", "public_csv")
            records.append(cleaned)
        return records

    if {"step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig"}.issubset(cols):
        # PaySim Mobile Money Dataset
        for idx, row in df.iterrows():
            step_hours = int(row.get("step", 0) or 0)
            tx_ts = base_time + timedelta(hours=step_hours, seconds=idx % 3600)
            raw_type = str(row.get("type", "PAYMENT")).upper()
            channel = "mobile" if raw_type in {"PAYMENT", "TRANSFER"} else "api"
            is_fraud = bool(int(row["isFraud"])) if "isFraud" in cols and pd.notna(row["isFraud"]) else None
            records.append(
                {
                    "transaction_id": f"PAYSIM-{idx}-{uuid.uuid4().hex[:8].upper()}",
                    "account_id": str(row.get("nameOrig", f"PS-{idx}")),
                    "counterparty_id": None if pd.isna(row.get("nameDest")) else str(row.get("nameDest")),
                    "amount": float(row.get("amount", 0.0)),
                    "currency": "USD",
                    "transaction_type": raw_type,
                    "channel": channel,
                    "merchant_category": "peer_transfer" if raw_type in {"TRANSFER", "CASH_OUT"} else "general",
                    "country": "US",
                    "home_country": "US",
                    "account_balance_before": float(row.get("oldbalanceOrg", 0.0)),
                    "account_balance_after": float(row.get("newbalanceOrig", 0.0)),
                    "is_known_fraud": is_fraud,
                    "data_source": "public_csv",
                    "transaction_timestamp": tx_ts.isoformat(),
                }
            )
        return records

    if {"Time", "Amount", "Class"}.issubset(cols) or {"V1", "Amount", "Class"}.issubset(cols):
        # ULB Credit Card Fraud Dataset
        for idx, row in df.iterrows():
            sec = float(row.get("Time", idx * 10) or 0)
            tx_ts = base_time + timedelta(seconds=sec)
            is_fraud = bool(int(row["Class"])) if "Class" in cols and pd.notna(row["Class"]) else None
            records.append(
                {
                    "transaction_id": f"ULB-{idx}-{uuid.uuid4().hex[:8].upper()}",
                    "account_id": f"ULB-CARD-{(idx % 200) + 1:04d}",
                    "amount": max(float(row.get("Amount", 1.0)), 0.01),
                    "currency": "EUR",
                    "transaction_type": "CARD_PURCHASE",
                    "channel": "pos" if float(row.get("Amount", 0.0)) < 150 else "web",
                    "merchant_category": "ecommerce",
                    "country": "EU",
                    "home_country": "EU",
                    "is_known_fraud": is_fraud,
                    "data_source": "public_csv",
                    "transaction_timestamp": tx_ts.isoformat(),
                }
            )
        return records

    # Generic fallback: pass rows through so validation captures specific missing fields into DLQ
    for row in df.to_dict(orient="records"):
        records.append({k: (None if pd.isna(v) else v) for k, v in row.items()})
    return records
