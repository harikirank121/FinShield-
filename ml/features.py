"""Leakage-free behavioral and contextual feature engineering shared by training and inference."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

FEATURE_COLUMNS: List[str] = [
    "amount_log",
    "amount_to_avg_ratio",
    "tx_count_1h",
    "tx_count_24h",
    "tx_amount_24h",
    "time_since_last_tx_sec",
    "is_night_tx",
    "is_weekend",
    "country_mismatch",
    "new_device_flag",
    "balance_drain_ratio",
    "channel_risk_index",
    "merchant_risk_index",
]

CHANNEL_RISK_MAP: Dict[str, float] = {
    "web": 0.55,
    "api": 0.70,
    "mobile": 0.45,
    "atm": 0.65,
    "pos": 0.25,
}

MERCHANT_RISK_MAP: Dict[str, float] = {
    "crypto_exchange": 0.90,
    "wire_transfer": 0.85,
    "gaming": 0.75,
    "electronics": 0.65,
    "travel": 0.60,
    "luxury_retail": 0.70,
    "peer_transfer": 0.65,
    "ecommerce": 0.50,
    "utilities": 0.20,
    "groceries": 0.15,
    "healthcare": 0.20,
    "general": 0.40,
}


@dataclass
class AccountHistorySnapshot:
    """Strictly causal historical statistics prior to the current transaction."""

    avg_amount: float = 0.0
    tx_count_1h: int = 0
    tx_count_24h: int = 0
    tx_amount_24h: float = 0.0
    time_since_last_tx_sec: float = 86400.0
    known_devices: Optional[set] = None


def _ensure_utc(ts: Any) -> datetime:
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def compute_single_features(
    tx: Dict[str, Any],
    history: Optional[AccountHistorySnapshot] = None,
) -> Dict[str, float]:
    """Compute engineered features for one transaction using only prior account history."""
    hist = history or AccountHistorySnapshot()
    amount = max(float(tx.get("amount", 0.0)), 0.0)
    ts = _ensure_utc(tx["transaction_timestamp"])

    amount_log = math.log1p(amount)
    baseline_avg = hist.avg_amount if hist.avg_amount > 1.0 else max(amount, 50.0)
    amount_to_avg_ratio = min(amount / baseline_avg, 50.0)

    hour = ts.hour
    is_night_tx = 1 if (hour >= 23 or hour < 5) else 0
    is_weekend = 1 if ts.weekday() >= 5 else 0

    country = str(tx.get("country") or "US").upper()
    home_country = str(tx.get("home_country") or country).upper()
    country_mismatch = 1 if country != home_country else 0

    device_id = tx.get("device_id")
    if hist.known_devices and device_id:
        new_device_flag = 0 if device_id in hist.known_devices else 1
    elif device_id and str(device_id).startswith("new_"):
        new_device_flag = 1
    else:
        new_device_flag = 0

    bal_before = tx.get("account_balance_before")
    bal_after = tx.get("account_balance_after")
    if bal_before is not None and float(bal_before) > 0:
        b_before = float(bal_before)
        b_after = float(bal_after) if bal_after is not None else max(b_before - amount, 0.0)
        balance_drain_ratio = min(max((b_before - b_after) / b_before, 0.0), 1.0)
    else:
        balance_drain_ratio = 0.0

    channel = str(tx.get("channel") or "web").lower()
    merchant_cat = str(tx.get("merchant_category") or "general").lower()

    return {
        "amount_log": round(amount_log, 6),
        "amount_to_avg_ratio": round(amount_to_avg_ratio, 4),
        "tx_count_1h": int(hist.tx_count_1h),
        "tx_count_24h": int(hist.tx_count_24h),
        "tx_amount_24h": round(float(hist.tx_amount_24h), 2),
        "time_since_last_tx_sec": round(float(hist.time_since_last_tx_sec), 2),
        "is_night_tx": is_night_tx,
        "is_weekend": is_weekend,
        "country_mismatch": country_mismatch,
        "new_device_flag": new_device_flag,
        "balance_drain_ratio": round(balance_drain_ratio, 4),
        "channel_risk_index": CHANNEL_RISK_MAP.get(channel, 0.40),
        "merchant_risk_index": MERCHANT_RISK_MAP.get(merchant_cat, 0.40),
    }


def compute_batch_features_causal(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute causal features across a DataFrame sorted chronologically per account.
    Never looks at future rows, eliminating temporal data leakage.
    """
    if df.empty:
        return pd.DataFrame(columns=FEATURE_COLUMNS)

    work = df.copy()
    work["_orig_idx"] = work.index
    work["_ts"] = pd.to_datetime(work["transaction_timestamp"], format="ISO8601", utc=True)
    work = work.sort_values(["account_id", "_ts", "transaction_id"]).reset_index(drop=True)

    feature_rows: List[Dict[str, Any]] = []
    account_state: Dict[str, Dict[str, Any]] = {}

    for _, row in work.iterrows():
        acct = str(row["account_id"])
        ts = row["_ts"].to_pydatetime()
        amount = float(row["amount"])
        device_id = row.get("device_id")

        state = account_state.setdefault(
            acct,
            {"amounts": [], "events": [], "devices": set()},
        )

        one_hour_ago = ts - timedelta(hours=1)
        day_ago = ts - timedelta(hours=24)
        recent_24h = [(t, a) for (t, a) in state["events"] if t >= day_ago]
        state["events"] = recent_24h
        recent_1h = [(t, a) for (t, a) in recent_24h if t >= one_hour_ago]

        avg_amt = sum(state["amounts"]) / len(state["amounts"]) if state["amounts"] else 0.0
        last_ts = recent_24h[-1][0] if recent_24h else None
        delta_sec = (ts - last_ts).total_seconds() if last_ts else 86400.0

        snap = AccountHistorySnapshot(
            avg_amount=avg_amt,
            tx_count_1h=len(recent_1h),
            tx_count_24h=len(recent_24h),
            tx_amount_24h=sum(a for _, a in recent_24h),
            time_since_last_tx_sec=max(delta_sec, 0.0),
            known_devices=set(state["devices"]) if state["devices"] else None,
        )

        feats = compute_single_features(row.to_dict(), snap)
        feats["_orig_idx"] = row["_orig_idx"]
        feature_rows.append(feats)

        # Update causal history AFTER computing features for current tx
        state["amounts"].append(amount)
        state["events"].append((ts, amount))
        if device_id and pd.notna(device_id):
            state["devices"].add(str(device_id))

    feat_df = pd.DataFrame(feature_rows).sort_values("_orig_idx").drop(columns=["_orig_idx"])
    feat_df.index = df.index
    return feat_df[FEATURE_COLUMNS]
