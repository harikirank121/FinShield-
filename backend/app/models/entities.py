"""SQLAlchemy ORM models matching DATABASE_SCHEMA.md with PostgreSQL JSONB/UUID support."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from backend.app.core.database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="viewer")  # admin | analyst | viewer
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(150), nullable=False)
    source_type = Column(String(40), nullable=False)  # synthetic | public_csv | stream
    file_name = Column(String(255), nullable=True)
    total_rows = Column(Integer, nullable=False, default=0)
    valid_rows = Column(Integer, nullable=False, default=0)
    invalid_rows = Column(Integer, nullable=False, default=0)
    duplicate_rows = Column(Integer, nullable=False, default=0)
    fraud_rows = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="pending")
    metadata_json = Column(JSONType, nullable=False, default=dict)
    created_by = Column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    transactions = relationship("Transaction", back_populates="dataset")


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_name = Column(String(100), nullable=False)
    pipeline_type = Column(String(40), nullable=False)  # kafka_stream | batch_etl | spark_features | ml_training
    status = Column(String(30), nullable=False, default="running")
    records_read = Column(Integer, nullable=False, default=0)
    records_processed = Column(Integer, nullable=False, default=0)
    records_deduplicated = Column(Integer, nullable=False, default=0)
    records_dlq = Column(Integer, nullable=False, default=0)
    latency_ms_avg = Column(Float, nullable=False, default=0.0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transaction_id = Column(String(100), unique=True, nullable=False, index=True)
    dataset_id = Column(Uuid(as_uuid=True), ForeignKey("datasets.id"), nullable=True, index=True)
    pipeline_run_id = Column(Uuid(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=True)
    account_id = Column(String(80), nullable=False, index=True)
    counterparty_id = Column(String(80), nullable=True)
    amount = Column(Numeric(14, 2), nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    transaction_type = Column(String(40), nullable=False)
    channel = Column(String(30), nullable=False)
    merchant_id = Column(String(80), nullable=True)
    merchant_category = Column(String(60), nullable=False)
    country = Column(String(10), nullable=False)
    home_country = Column(String(10), nullable=False)
    device_id = Column(String(100), nullable=True)
    ip_address = Column(String(45), nullable=True)
    account_balance_before = Column(Numeric(14, 2), nullable=True)
    account_balance_after = Column(Numeric(14, 2), nullable=True)
    is_known_fraud = Column(Boolean, nullable=True)
    data_source = Column(String(40), nullable=False, default="synthetic")
    imputed_fields = Column(JSONType, nullable=False, default=list)
    transaction_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    ingested_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    dataset = relationship("Dataset", back_populates="transactions")
    features = relationship(
        "TransactionFeature",
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
    )
    prediction = relationship(
        "FraudPrediction",
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
    )
    alert = relationship(
        "FraudAlert",
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
    )


class TransactionFeature(Base):
    __tablename__ = "transaction_features"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transaction_pk = Column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    amount_log = Column(Float, nullable=False)
    amount_to_avg_ratio = Column(Float, nullable=False)
    tx_count_1h = Column(Integer, nullable=False)
    tx_count_24h = Column(Integer, nullable=False)
    tx_amount_24h = Column(Float, nullable=False)
    time_since_last_tx_sec = Column(Float, nullable=False)
    is_night_tx = Column(Integer, nullable=False)
    is_weekend = Column(Integer, nullable=False)
    country_mismatch = Column(Integer, nullable=False)
    new_device_flag = Column(Integer, nullable=False)
    balance_drain_ratio = Column(Float, nullable=False)
    channel_risk_index = Column(Float, nullable=False)
    merchant_risk_index = Column(Float, nullable=False)
    computed_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    transaction = relationship("Transaction", back_populates="features")


class FraudRule(Base):
    __tablename__ = "fraud_rules"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_code = Column(String(60), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    condition_field = Column(String(80), nullable=False)
    operator = Column(String(20), nullable=False)  # gt | gte | lt | eq | in
    threshold_value = Column(String(80), nullable=False)
    risk_weight = Column(Integer, nullable=False)
    severity = Column(String(20), nullable=False)  # low | medium | high
    is_active = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    version_tag = Column(String(50), unique=True, nullable=False)
    algorithm = Column(String(80), nullable=False)
    training_dataset_id = Column(Uuid(as_uuid=True), ForeignKey("datasets.id"), nullable=True)
    artifact_path = Column(String(255), nullable=False)
    feature_columns = Column(JSONType, nullable=False, default=list)
    hyperparameters = Column(JSONType, nullable=False, default=dict)
    train_samples = Column(Integer, nullable=False, default=0)
    test_samples = Column(Integer, nullable=False, default=0)
    fraud_rate_train = Column(Float, nullable=False, default=0.0)
    fraud_rate_test = Column(Float, nullable=False, default=0.0)
    roc_auc = Column(Float, nullable=False, default=0.0)
    pr_auc = Column(Float, nullable=False, default=0.0)
    f1_score = Column(Float, nullable=False, default=0.0)
    precision_score = Column(Float, nullable=False, default=0.0)
    recall_score = Column(Float, nullable=False, default=0.0)
    confusion_matrix = Column(JSONType, nullable=False, default=dict)
    is_active = Column(Boolean, nullable=False, default=False)
    trained_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class FraudPrediction(Base):
    __tablename__ = "fraud_predictions"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transaction_pk = Column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    model_version_id = Column(Uuid(as_uuid=True), ForeignKey("model_versions.id"), nullable=True)
    ml_probability = Column(Float, nullable=False)
    rule_score = Column(Float, nullable=False)
    risk_score = Column(Float, nullable=False, index=True)
    risk_tier = Column(String(20), nullable=False, index=True)  # low | medium | high
    triggered_rules = Column(JSONType, nullable=False, default=list)
    top_risk_factors = Column(JSONType, nullable=False, default=list)
    explanation_summary = Column(Text, nullable=False)
    scored_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    transaction = relationship("Transaction", back_populates="prediction")
    model_version = relationship("ModelVersion")


class FraudAlert(Base):
    __tablename__ = "fraud_alerts"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    alert_code = Column(String(40), unique=True, nullable=False)
    transaction_pk = Column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    prediction_id = Column(Uuid(as_uuid=True), ForeignKey("fraud_predictions.id"), nullable=False)
    severity = Column(String(20), nullable=False)  # medium | high
    status = Column(String(30), nullable=False, default="open", index=True)
    assigned_to = Column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    analyst_feedback = Column(String(40), nullable=True)
    resolution_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    transaction = relationship("Transaction", back_populates="alert")
    prediction = relationship("FraudPrediction")
    assignee = relationship("User")
    notes = relationship("InvestigationNote", back_populates="alert", cascade="all, delete-orphan")


class InvestigationNote(Base):
    __tablename__ = "investigation_notes"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    alert_id = Column(Uuid(as_uuid=True), ForeignKey("fraud_alerts.id", ondelete="CASCADE"), nullable=False)
    author_id = Column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    note = Column(Text, nullable=False)
    action_taken = Column(String(40), nullable=False, default="comment")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    alert = relationship("FraudAlert", back_populates="notes")
    author = relationship("User")


class DeadLetterEvent(Base):
    __tablename__ = "dead_letter_events"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_topic = Column(String(100), nullable=False)
    raw_payload = Column(JSONType, nullable=False)
    error_type = Column(String(80), nullable=False)
    error_message = Column(Text, nullable=False)
    retry_count = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="pending_retry")
    pipeline_run_id = Column(Uuid(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_retried_at = Column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    user_email = Column(String(255), nullable=True)
    action = Column(String(80), nullable=False)
    resource_type = Column(String(60), nullable=False)
    resource_id = Column(String(100), nullable=True)
    details = Column(JSONType, nullable=False, default=dict)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
