"""Transaction ingestion, listing, detail inspection, and live SSE streaming."""

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.config import get_settings
from backend.app.core.database import SessionLocal, get_db
from backend.app.models.entities import FraudAlert, FraudPrediction, Transaction, User
from backend.app.schemas.api import SimulateStreamRequest, TransactionIngestRequest
from backend.app.services.audit_service import record_audit_log
from pipelines.batch_etl import ingest_batch_records, process_single_transaction
from pipelines.kafka_client import FinShieldKafkaProducer
from pipelines.synthetic_generator import generate_synthetic_transactions

router = APIRouter(prefix="/transactions", tags=["Transactions"])


def _serialize_tx_summary(tx: Transaction) -> Dict[str, Any]:
    pred = tx.prediction
    alert = tx.alert
    return {
        "id": str(tx.id),
        "transaction_id": tx.transaction_id,
        "account_id": tx.account_id,
        "counterparty_id": tx.counterparty_id,
        "amount": float(tx.amount),
        "currency": tx.currency,
        "transaction_type": tx.transaction_type,
        "channel": tx.channel,
        "merchant_id": tx.merchant_id,
        "merchant_category": tx.merchant_category,
        "country": tx.country,
        "home_country": tx.home_country,
        "device_id": tx.device_id,
        "is_known_fraud": tx.is_known_fraud,
        "data_source": tx.data_source,
        "transaction_timestamp": tx.transaction_timestamp.isoformat(),
        "ingested_at": tx.ingested_at.isoformat(),
        "risk_score": pred.risk_score if pred else None,
        "risk_tier": pred.risk_tier if pred else None,
        "ml_probability": pred.ml_probability if pred else None,
        "rule_score": pred.rule_score if pred else None,
        "alert_id": str(alert.id) if alert else None,
        "alert_code": alert.alert_code if alert else None,
        "alert_status": alert.status if alert else None,
    }


@router.get("")
def list_transactions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    risk_tier: Optional[str] = Query(default=None),
    channel: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = (
        select(Transaction)
        .options(joinedload(Transaction.prediction), joinedload(Transaction.alert))
        .order_by(desc(Transaction.transaction_timestamp))
    )
    count_stmt = select(func.count(Transaction.id))

    if risk_tier:
        stmt = stmt.join(FraudPrediction, FraudPrediction.transaction_pk == Transaction.id).where(
            FraudPrediction.risk_tier == risk_tier.lower()
        )
        count_stmt = count_stmt.join(FraudPrediction, FraudPrediction.transaction_pk == Transaction.id).where(
            FraudPrediction.risk_tier == risk_tier.lower()
        )
    if channel:
        stmt = stmt.where(Transaction.channel == channel.lower())
        count_stmt = count_stmt.where(Transaction.channel == channel.lower())
    if search:
        like_term = f"%{search.strip()}%"
        cond = Transaction.transaction_id.ilike(like_term) | Transaction.account_id.ilike(like_term)
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.offset(offset).limit(limit)).scalars().all()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [_serialize_tx_summary(tx) for tx in rows],
    }


@router.get("/stream/events")
async def stream_transaction_events(
    _: User = Depends(get_current_user),
):
    """Server-Sent Events stream emitting latest scored transactions every 2 seconds."""

    async def event_generator():
        last_seen_ids = set()
        for _ in range(30):  # bounded stream session; client reconnects automatically
            db = SessionLocal()
            try:
                rows = (
                    db.execute(
                        select(Transaction)
                        .options(joinedload(Transaction.prediction), joinedload(Transaction.alert))
                        .order_by(desc(Transaction.ingested_at))
                        .limit(15)
                    )
                    .scalars()
                    .all()
                )
                fresh = [r for r in reversed(rows) if r.transaction_id not in last_seen_ids]
                for r in fresh:
                    last_seen_ids.add(r.transaction_id)
                if len(last_seen_ids) > 200:
                    last_seen_ids.clear()

                payload = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "transactions": [_serialize_tx_summary(r) for r in fresh],
                }
                yield f"data: {json.dumps(payload)}\n\n"
            finally:
                db.close()
            await asyncio.sleep(2.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/{transaction_id}")
def get_transaction_detail(
    transaction_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    tx = (
        db.execute(
            select(Transaction)
            .options(
                joinedload(Transaction.features),
                joinedload(Transaction.prediction),
                joinedload(Transaction.alert),
            )
            .where(Transaction.transaction_id == transaction_id)
        )
        .scalar_one_or_none()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    detail = _serialize_tx_summary(tx)
    detail["ip_address"] = tx.ip_address
    detail["account_balance_before"] = float(tx.account_balance_before) if tx.account_balance_before is not None else None
    detail["account_balance_after"] = float(tx.account_balance_after) if tx.account_balance_after is not None else None
    detail["imputed_fields"] = tx.imputed_fields
    detail["dataset_id"] = str(tx.dataset_id) if tx.dataset_id else None
    detail["pipeline_run_id"] = str(tx.pipeline_run_id) if tx.pipeline_run_id else None

    if tx.features:
        f = tx.features
        detail["features"] = {
            "amount_log": f.amount_log,
            "amount_to_avg_ratio": f.amount_to_avg_ratio,
            "tx_count_1h": f.tx_count_1h,
            "tx_count_24h": f.tx_count_24h,
            "tx_amount_24h": f.tx_amount_24h,
            "time_since_last_tx_sec": f.time_since_last_tx_sec,
            "is_night_tx": f.is_night_tx,
            "is_weekend": f.is_weekend,
            "country_mismatch": f.country_mismatch,
            "new_device_flag": f.new_device_flag,
            "balance_drain_ratio": f.balance_drain_ratio,
            "channel_risk_index": f.channel_risk_index,
            "merchant_risk_index": f.merchant_risk_index,
        }
    else:
        detail["features"] = None

    if tx.prediction:
        p = tx.prediction
        detail["prediction"] = {
            "id": str(p.id),
            "ml_probability": p.ml_probability,
            "rule_score": p.rule_score,
            "risk_score": p.risk_score,
            "risk_tier": p.risk_tier,
            "triggered_rules": p.triggered_rules,
            "top_risk_factors": p.top_risk_factors,
            "explanation_summary": p.explanation_summary,
            "scored_at": p.scored_at.isoformat(),
        }
    else:
        detail["prediction"] = None

    return detail


@router.post("/ingest", status_code=status.HTTP_201_CREATED)
def ingest_single_transaction(
    payload: TransactionIngestRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    settings = get_settings()
    raw = payload.model_dump()
    if not raw.get("transaction_id"):
        raw["transaction_id"] = f"TX-API-{uuid.uuid4().hex[:10].upper()}"
    if not raw.get("transaction_timestamp"):
        raw["transaction_timestamp"] = datetime.now(timezone.utc).isoformat()
    raw["data_source"] = "api_ingest"

    producer = FinShieldKafkaProducer(enabled=settings.KAFKA_ENABLED)
    if settings.KAFKA_ENABLED and producer._producer:
        producer.publish(settings.KAFKA_TOPIC_RAW, raw["transaction_id"], raw)
        producer.flush()

    result = process_single_transaction(
        db=db,
        raw_payload=raw,
        kafka_producer=producer,
        source_topic="api.ingest",
    )
    record_audit_log(
        db,
        action="transaction_ingested",
        resource_type="transaction",
        resource_id=raw["transaction_id"],
        user=current_user,
        details=result,
        ip_address=request.client.host if request.client else None,
    )
    return result


@router.post("/stream-simulate")
def simulate_live_stream(
    payload: SimulateStreamRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    settings = get_settings()
    records = generate_synthetic_transactions(
        count=payload.count,
        fraud_rate=payload.fraud_rate,
        seed=uuid.uuid4().int % 100000,
        start_time=datetime.now(timezone.utc),
        inject_invalid_count=payload.inject_invalid_count,
        data_source="live_stream",
    )
    summary = ingest_batch_records(
        db=db,
        records=records,
        pipeline_name="live_stream_simulation",
        pipeline_type="kafka_stream" if settings.KAFKA_ENABLED else "batch_etl",
        publish_kafka=settings.KAFKA_ENABLED,
    )
    record_audit_log(
        db,
        action="stream_simulated",
        resource_type="pipeline_run",
        resource_id=summary["pipeline_run_id"],
        user=current_user,
        details=summary,
        ip_address=request.client.host if request.client else None,
    )
    return summary
