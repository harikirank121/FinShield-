"""End-to-end minimal pipeline verification: ingestion -> validation -> dedup -> scoring -> DB -> DLQ replay."""

from sqlalchemy import func, select

from backend.app.models.entities import DeadLetterEvent, FraudAlert, FraudPrediction, Transaction
from pipelines.batch_etl import ingest_batch_records, replay_dead_letter_event
from pipelines.synthetic_generator import generate_synthetic_transactions


def test_end_to_end_pipeline_idempotency_and_dlq_replay(db_session):
    records = generate_synthetic_transactions(
        count=30,
        fraud_rate=0.15,
        seed=7,
        inject_invalid_count=2,
    )
    summary1 = ingest_batch_records(db_session, records, pipeline_name="test_e2e_run")
    assert summary1["records_read"] == 32
    assert summary1["records_processed"] == 30
    assert summary1["records_dlq"] == 2
    assert summary1["records_deduplicated"] == 0

    tx_count = db_session.execute(select(func.count(Transaction.id))).scalar_one()
    pred_count = db_session.execute(select(func.count(FraudPrediction.id))).scalar_one()
    dlq_count = db_session.execute(select(func.count(DeadLetterEvent.id))).scalar_one()
    assert tx_count == 30
    assert pred_count == 30
    assert dlq_count == 2

    # Re-ingest exact same valid transactions -> must be idempotently deduplicated
    valid_only = [r for r in records if not str(r.get("transaction_id", "")).startswith("TX-BAD")]
    summary2 = ingest_batch_records(db_session, valid_only, pipeline_name="test_e2e_dedup")
    assert summary2["records_processed"] == 0
    assert summary2["records_deduplicated"] == 30
    assert db_session.execute(select(func.count(Transaction.id))).scalar_one() == 30

    # Replay one DLQ event with corrected payload
    dlq_event = db_session.execute(select(DeadLetterEvent)).scalars().first()
    replay_res = replay_dead_letter_event(
        db_session,
        dlq_id=dlq_event.id,
        patched_payload={
            "transaction_id": "TX-REPLAYED-001",
            "account_id": "ACCT-9001",
            "amount": 6200.0,
            "currency": "USD",
            "transaction_type": "WIRE",
            "channel": "api",
            "merchant_category": "crypto_exchange",
            "country": "RU",
            "home_country": "US",
            "device_id": "new_dev_901",
            "account_balance_before": 6500.0,
            "account_balance_after": 300.0,
            "transaction_timestamp": "2026-03-01T02:15:00Z",
        },
    )
    assert replay_res["dlq_status"] == "reprocessed"
    assert db_session.execute(select(func.count(Transaction.id))).scalar_one() == 31
    assert db_session.execute(select(func.count(FraudAlert.id))).scalar_one() >= 1
