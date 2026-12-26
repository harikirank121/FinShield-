"""Tests for schema validation, missing value imputation, deduplication, and CSV adapters."""

from datetime import datetime, timezone

from pipelines.deduplication import is_duplicate_transaction
from pipelines.public_ingest import parse_public_csv_records
from pipelines.validation import validate_and_impute_transaction


def test_validation_imputes_missing_non_critical_fields():
    raw = {
        "transaction_id": "TX-VAL-001",
        "account_id": "ACCT-101",
        "amount": 125.50,
        "account_balance_before": 1000.0,
        "transaction_timestamp": "2026-02-01T12:00:00Z",
    }
    cleaned, imputed, err = validate_and_impute_transaction(raw)
    assert err is None
    assert cleaned is not None
    assert cleaned["currency"] == "USD"
    assert cleaned["channel"] == "web"
    assert float(cleaned["account_balance_after"]) == 874.50
    assert "currency" in imputed
    assert "account_balance_after" in imputed


def test_validation_rejects_negative_amount_and_bad_timestamp():
    raw = {
        "transaction_id": "TX-BAD-1",
        "account_id": "",
        "amount": -20.0,
        "transaction_timestamp": "invalid-date",
    }
    cleaned, _, err = validate_and_impute_transaction(raw)
    assert cleaned is None
    assert err is not None


def test_public_csv_adapters_paysim_and_ulb():
    paysim_csv = (
        b"step,type,amount,nameOrig,oldbalanceOrg,newbalanceOrig,nameDest,isFraud\n"
        b"1,TRANSFER,5000.0,C123,5000.0,0.0,M999,1\n"
    )
    paysim_records = parse_public_csv_records(paysim_csv)
    assert len(paysim_records) == 1
    assert paysim_records[0]["transaction_type"] == "TRANSFER"
    assert paysim_records[0]["is_known_fraud"] is True

    ulb_csv = b"Time,V1,Amount,Class\n120.0,-1.35,245.50,0\n"
    ulb_records = parse_public_csv_records(ulb_csv)
    assert len(ulb_records) == 1
    assert ulb_records[0]["currency"] == "EUR"
    assert ulb_records[0]["is_known_fraud"] is False


def test_deduplication_check(db_session):
    assert is_duplicate_transaction(db_session, "TX-NON-EXISTENT") is False
    from backend.app.models.entities import Transaction
    from decimal import Decimal

    tx = Transaction(
        transaction_id="TX-DEDUP-1",
        account_id="ACCT-1",
        amount=Decimal("50.00"),
        currency="USD",
        transaction_type="CARD_PURCHASE",
        channel="web",
        merchant_category="groceries",
        country="US",
        home_country="US",
        transaction_timestamp=datetime.now(timezone.utc),
    )
    db_session.add(tx)
    db_session.commit()
    assert is_duplicate_transaction(db_session, "TX-DEDUP-1") is True
