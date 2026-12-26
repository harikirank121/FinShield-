"""Core ETL pipeline: validation, deduplication, causal features, scoring, DB persistence, and DLQ."""

import json
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.models.entities import (
    Dataset,
    DeadLetterEvent,
    FraudAlert,
    FraudPrediction,
    FraudRule,
    ModelVersion,
    PipelineRun,
    Transaction,
    TransactionFeature,
)
from ml.features import AccountHistorySnapshot, compute_single_features
from ml.rule_engine import DEFAULT_RULES, RuleDefinition
from ml.scorer import HybridRiskScorer
from pipelines.deduplication import is_duplicate_transaction
from pipelines.kafka_client import FinShieldKafkaProducer
from pipelines.validation import validate_and_impute_transaction

logger = get_logger(__name__)


def load_active_rules(db: Session) -> List[RuleDefinition]:
    """Load configurable rules from DB; seed defaults if empty."""
    rows = db.execute(select(FraudRule)).scalars().all()
    if not rows:
        for r in DEFAULT_RULES:
            db.add(
                FraudRule(
                    rule_code=r.rule_code,
                    name=r.name,
                    description=r.description,
                    condition_field=r.condition_field,
                    operator=r.operator,
                    threshold_value=r.threshold_value,
                    risk_weight=r.risk_weight,
                    severity=r.severity,
                    is_active=r.is_active,
                )
            )
        db.commit()
        rows = db.execute(select(FraudRule)).scalars().all()

    return [
        RuleDefinition(
            rule_code=r.rule_code,
            name=r.name,
            description=r.description,
            condition_field=r.condition_field,
            operator=r.operator,
            threshold_value=r.threshold_value,
            risk_weight=r.risk_weight,
            severity=r.severity,
            is_active=r.is_active,
        )
        for r in rows
    ]


def get_active_model_and_scorer(db: Session) -> Tuple[Optional[ModelVersion], HybridRiskScorer]:
    """Fetch active registered model version and construct HybridRiskScorer."""
    active_model = db.execute(
        select(ModelVersion).where(ModelVersion.is_active.is_(True)).order_by(desc(ModelVersion.trained_at)).limit(1)
    ).scalar_one_or_none()
    artifact = active_model.artifact_path if active_model else None
    return active_model, HybridRiskScorer(artifact_path=artifact)


def build_account_history(db: Session, account_id: str, tx_timestamp: datetime) -> AccountHistorySnapshot:
    """Query strictly prior transactions for causal account feature computation."""
    if tx_timestamp.tzinfo is None:
        tx_timestamp = tx_timestamp.replace(tzinfo=timezone.utc)

    prior_txs = (
        db.execute(
            select(Transaction)
            .where(Transaction.account_id == account_id)
            .where(Transaction.transaction_timestamp < tx_timestamp)
            .order_by(desc(Transaction.transaction_timestamp))
            .limit(100)
        )
        .scalars()
        .all()
    )
    if not prior_txs:
        return AccountHistorySnapshot()

    amounts = [float(t.amount) for t in prior_txs]
    one_hour_ago = tx_timestamp - timedelta(hours=1)
    day_ago = tx_timestamp - timedelta(hours=24)

    tx_1h = []
    tx_24h = []
    known_devices = set()
    for t in prior_txs:
        t_ts = t.transaction_timestamp
        if t_ts.tzinfo is None:
            t_ts = t_ts.replace(tzinfo=timezone.utc)
        if t_ts >= day_ago:
            tx_24h.append(float(t.amount))
        if t_ts >= one_hour_ago:
            tx_1h.append(float(t.amount))
        if t.device_id:
            known_devices.add(t.device_id)

    latest_ts = prior_txs[0].transaction_timestamp
    if latest_ts.tzinfo is None:
        latest_ts = latest_ts.replace(tzinfo=timezone.utc)
    delta_sec = max((tx_timestamp - latest_ts).total_seconds(), 0.0)

    return AccountHistorySnapshot(
        avg_amount=sum(amounts) / len(amounts),
        tx_count_1h=len(tx_1h),
        tx_count_24h=len(tx_24h),
        tx_amount_24h=sum(tx_24h),
        time_since_last_tx_sec=delta_sec,
        known_devices=known_devices or None,
    )


def process_single_transaction(
    db: Session,
    raw_payload: Dict[str, Any],
    dataset_id: Optional[uuid.UUID] = None,
    pipeline_run_id: Optional[uuid.UUID] = None,
    scorer: Optional[HybridRiskScorer] = None,
    active_model: Optional[ModelVersion] = None,
    rules: Optional[List[RuleDefinition]] = None,
    kafka_producer: Optional[FinShieldKafkaProducer] = None,
    source_topic: str = "finshield.transactions.raw",
) -> Dict[str, Any]:
    """
    Idempotently validate, enrich, score, and persist a single transaction.
    Invalid payloads are logged to DeadLetterEvent.
    """
    settings = get_settings()
    cleaned, imputed_fields, err = validate_and_impute_transaction(raw_payload)
    if err or cleaned is None:
        safe_payload = (
            json.loads(json.dumps(raw_payload, default=str))
            if isinstance(raw_payload, dict)
            else {"raw": str(raw_payload)}
        )
        dlq = DeadLetterEvent(
            source_topic=source_topic,
            raw_payload=safe_payload,
            error_type="SchemaValidationError",
            error_message=err or "Unknown validation error",
            retry_count=0,
            status="pending_retry",
            pipeline_run_id=pipeline_run_id,
        )
        db.add(dlq)
        db.commit()
        if kafka_producer:
            kafka_producer.publish(
                settings.KAFKA_TOPIC_DLQ,
                str(raw_payload.get("transaction_id", "invalid") if isinstance(raw_payload, dict) else "invalid"),
                {"error": err, "payload": raw_payload},
            )
        logger.warning("Routed invalid transaction to DLQ", extra={"event_type": "dlq_routed"})
        return {"status": "dlq", "error": err}

    tx_id = cleaned["transaction_id"]
    if is_duplicate_transaction(db, tx_id):
        logger.info("Skipped duplicate transaction", extra={"transaction_id": tx_id, "event_type": "deduplicated"})
        return {"status": "duplicate", "transaction_id": tx_id}

    if active_model is None or scorer is None:
        active_model, scorer = get_active_model_and_scorer(db)
    if rules is None:
        rules = load_active_rules(db)

    history = build_account_history(db, cleaned["account_id"], cleaned["transaction_timestamp"])
    features = compute_single_features(cleaned, history)
    scoring = scorer.score_transaction(
        cleaned,
        features,
        rules=rules,
        medium_threshold=settings.ALERT_RISK_THRESHOLD,
        high_threshold=settings.HIGH_RISK_THRESHOLD,
    )

    tx = Transaction(
        transaction_id=tx_id,
        dataset_id=dataset_id,
        pipeline_run_id=pipeline_run_id,
        account_id=cleaned["account_id"],
        counterparty_id=cleaned.get("counterparty_id"),
        amount=Decimal(str(cleaned["amount"])),
        currency=cleaned["currency"],
        transaction_type=cleaned["transaction_type"],
        channel=cleaned["channel"],
        merchant_id=cleaned.get("merchant_id"),
        merchant_category=cleaned["merchant_category"],
        country=cleaned["country"],
        home_country=cleaned["home_country"],
        device_id=cleaned.get("device_id"),
        ip_address=cleaned.get("ip_address"),
        account_balance_before=Decimal(str(cleaned["account_balance_before"]))
        if cleaned.get("account_balance_before") is not None
        else None,
        account_balance_after=Decimal(str(cleaned["account_balance_after"]))
        if cleaned.get("account_balance_after") is not None
        else None,
        is_known_fraud=cleaned.get("is_known_fraud"),
        data_source=cleaned.get("data_source", "stream"),
        imputed_fields=imputed_fields,
        transaction_timestamp=cleaned["transaction_timestamp"],
    )
    db.add(tx)
    db.flush()

    tx_feat = TransactionFeature(transaction_pk=tx.id, **features)
    db.add(tx_feat)

    pred = FraudPrediction(
        transaction_pk=tx.id,
        model_version_id=active_model.id if active_model else None,
        ml_probability=scoring["ml_probability"],
        rule_score=scoring["rule_score"],
        risk_score=scoring["risk_score"],
        risk_tier=scoring["risk_tier"],
        triggered_rules=scoring["triggered_rules"],
        top_risk_factors=scoring["top_risk_factors"],
        explanation_summary=scoring["explanation_summary"],
    )
    db.add(pred)
    db.flush()

    alert_created = False
    if scoring["risk_tier"] in {"medium", "high"}:
        alert = FraudAlert(
            alert_code=f"ALT-{uuid.uuid4().hex[:8].upper()}",
            transaction_pk=tx.id,
            prediction_id=pred.id,
            severity=scoring["risk_tier"],
            status="open",
        )
        db.add(alert)
        alert_created = True
        if kafka_producer:
            kafka_producer.publish(
                settings.KAFKA_TOPIC_ALERTS,
                tx_id,
                {
                    "alert_code": alert.alert_code,
                    "transaction_id": tx_id,
                    "risk_score": scoring["risk_score"],
                    "severity": scoring["risk_tier"],
                },
            )

    db.commit()
    logger.info(
        "Processed and scored transaction",
        extra={
            "transaction_id": tx_id,
            "pipeline_run_id": str(pipeline_run_id) if pipeline_run_id else None,
            "event_type": "transaction_scored",
        },
    )
    return {
        "status": "processed",
        "transaction_id": tx_id,
        "transaction_pk": str(tx.id),
        "risk_score": scoring["risk_score"],
        "risk_tier": scoring["risk_tier"],
        "alert_created": alert_created,
    }


def ingest_batch_records(
    db: Session,
    records: List[Dict[str, Any]],
    pipeline_name: str = "batch_etl_ingestion",
    pipeline_type: str = "batch_etl",
    dataset: Optional[Dataset] = None,
    publish_kafka: bool = False,
) -> Dict[str, Any]:
    """Process a batch of transaction records with lineage, telemetry, and DLQ handling."""
    settings = get_settings()
    run = PipelineRun(
        pipeline_name=pipeline_name,
        pipeline_type=pipeline_type,
        status="running",
        records_read=len(records),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    active_model, scorer = get_active_model_and_scorer(db)
    rules = load_active_rules(db)
    kafka_producer = FinShieldKafkaProducer(enabled=publish_kafka and settings.KAFKA_ENABLED)

    # Sort chronologically if timestamps exist so causal features match timeline
    def _sort_key(item: Dict[str, Any]) -> str:
        return str(item.get("transaction_timestamp") or "")

    ordered = sorted(records, key=_sort_key)

    processed = 0
    deduplicated = 0
    dlq_count = 0
    fraud_count = 0
    latencies: List[float] = []

    try:
        for rec in ordered:
            t0 = time.perf_counter()
            if publish_kafka and kafka_producer._producer:
                kafka_producer.publish(
                    settings.KAFKA_TOPIC_RAW,
                    str(rec.get("transaction_id", "unknown")),
                    rec,
                )
            res = process_single_transaction(
                db=db,
                raw_payload=rec,
                dataset_id=dataset.id if dataset else None,
                pipeline_run_id=run.id,
                scorer=scorer,
                active_model=active_model,
                rules=rules,
                kafka_producer=kafka_producer,
            )
            latencies.append((time.perf_counter() - t0) * 1000.0)
            if res["status"] == "processed":
                processed += 1
                if rec.get("is_known_fraud") is True:
                    fraud_count += 1
            elif res["status"] == "duplicate":
                deduplicated += 1
            elif res["status"] == "dlq":
                dlq_count += 1

        kafka_producer.flush()
        run.records_processed = processed
        run.records_deduplicated = deduplicated
        run.records_dlq = dlq_count
        run.latency_ms_avg = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        run.status = "degraded" if dlq_count > 0 and processed == 0 else "completed"
        run.finished_at = datetime.now(timezone.utc)

        if dataset:
            dataset.total_rows = len(records)
            dataset.valid_rows = processed
            dataset.invalid_rows = dlq_count
            dataset.duplicate_rows = deduplicated
            dataset.fraud_rows = fraud_count
            dataset.status = "completed"

        db.commit()
    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.finished_at = datetime.now(timezone.utc)
        if dataset:
            dataset.status = "failed"
        db.commit()
        raise

    return {
        "pipeline_run_id": str(run.id),
        "records_read": len(records),
        "records_processed": processed,
        "records_deduplicated": deduplicated,
        "records_dlq": dlq_count,
        "latency_ms_avg": run.latency_ms_avg,
        "status": run.status,
    }


def replay_dead_letter_event(db: Session, dlq_id: uuid.UUID, patched_payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Retry processing a dead-letter event after inspection or payload correction."""
    dlq = db.execute(select(DeadLetterEvent).where(DeadLetterEvent.id == dlq_id)).scalar_one_or_none()
    if not dlq:
        raise ValueError("DeadLetterEvent not found")

    payload = patched_payload if patched_payload is not None else dlq.raw_payload
    res = process_single_transaction(db=db, raw_payload=payload, source_topic=dlq.source_topic)

    dlq.retry_count += 1
    dlq.last_retried_at = datetime.now(timezone.utc)
    if res["status"] in {"processed", "duplicate"}:
        dlq.status = "reprocessed"
    else:
        dlq.status = "dead_letter" if dlq.retry_count >= 3 else "pending_retry"
        dlq.error_message = res.get("error", dlq.error_message)
    db.commit()
    return {"dlq_id": str(dlq.id), "dlq_status": dlq.status, "result": res}
