"""Initial FinShield schema migration.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type():
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "datasets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invalid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fraud_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("metadata_json", _json_type(), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("pipeline_name", sa.String(length=100), nullable=False),
        sa.Column("pipeline_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("records_read", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_deduplicated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_dlq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms_avg", sa.Float(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "fraud_rules",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("rule_code", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("condition_field", sa.String(length=80), nullable=False),
        sa.Column("operator", sa.String(length=20), nullable=False),
        sa.Column("threshold_value", sa.String(length=80), nullable=False),
        sa.Column("risk_weight", sa.Integer(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("rule_code"),
    )

    op.create_table(
        "model_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("version_tag", sa.String(length=50), nullable=False),
        sa.Column("algorithm", sa.String(length=80), nullable=False),
        sa.Column("training_dataset_id", sa.Uuid(as_uuid=True), sa.ForeignKey("datasets.id"), nullable=True),
        sa.Column("artifact_path", sa.String(length=255), nullable=False),
        sa.Column("feature_columns", _json_type(), nullable=False),
        sa.Column("hyperparameters", _json_type(), nullable=False),
        sa.Column("train_samples", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("test_samples", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fraud_rate_train", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fraud_rate_test", sa.Float(), nullable=False, server_default="0"),
        sa.Column("roc_auc", sa.Float(), nullable=False, server_default="0"),
        sa.Column("pr_auc", sa.Float(), nullable=False, server_default="0"),
        sa.Column("f1_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("precision_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("recall_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("confusion_matrix", _json_type(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("version_tag"),
    )

    op.create_table(
        "transactions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("transaction_id", sa.String(length=100), nullable=False),
        sa.Column("dataset_id", sa.Uuid(as_uuid=True), sa.ForeignKey("datasets.id"), nullable=True),
        sa.Column("pipeline_run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pipeline_runs.id"), nullable=True),
        sa.Column("account_id", sa.String(length=80), nullable=False),
        sa.Column("counterparty_id", sa.String(length=80), nullable=True),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("transaction_type", sa.String(length=40), nullable=False),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("merchant_id", sa.String(length=80), nullable=True),
        sa.Column("merchant_category", sa.String(length=60), nullable=False),
        sa.Column("country", sa.String(length=10), nullable=False),
        sa.Column("home_country", sa.String(length=10), nullable=False),
        sa.Column("device_id", sa.String(length=100), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("account_balance_before", sa.Numeric(14, 2), nullable=True),
        sa.Column("account_balance_after", sa.Numeric(14, 2), nullable=True),
        sa.Column("is_known_fraud", sa.Boolean(), nullable=True),
        sa.Column("data_source", sa.String(length=40), nullable=False),
        sa.Column("imputed_fields", _json_type(), nullable=False),
        sa.Column("transaction_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_transactions_transaction_id", "transactions", ["transaction_id"], unique=True)
    op.create_index("ix_transactions_account_id", "transactions", ["account_id"])
    op.create_index("ix_transactions_dataset_id", "transactions", ["dataset_id"])
    op.create_index("ix_transactions_timestamp", "transactions", ["transaction_timestamp"])

    op.create_table(
        "transaction_features",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "transaction_pk",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transactions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("amount_log", sa.Float(), nullable=False),
        sa.Column("amount_to_avg_ratio", sa.Float(), nullable=False),
        sa.Column("tx_count_1h", sa.Integer(), nullable=False),
        sa.Column("tx_count_24h", sa.Integer(), nullable=False),
        sa.Column("tx_amount_24h", sa.Float(), nullable=False),
        sa.Column("time_since_last_tx_sec", sa.Float(), nullable=False),
        sa.Column("is_night_tx", sa.Integer(), nullable=False),
        sa.Column("is_weekend", sa.Integer(), nullable=False),
        sa.Column("country_mismatch", sa.Integer(), nullable=False),
        sa.Column("new_device_flag", sa.Integer(), nullable=False),
        sa.Column("balance_drain_ratio", sa.Float(), nullable=False),
        sa.Column("channel_risk_index", sa.Float(), nullable=False),
        sa.Column("merchant_risk_index", sa.Float(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("transaction_pk"),
    )

    op.create_table(
        "fraud_predictions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "transaction_pk",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transactions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("model_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("model_versions.id"), nullable=True),
        sa.Column("ml_probability", sa.Float(), nullable=False),
        sa.Column("rule_score", sa.Float(), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("risk_tier", sa.String(length=20), nullable=False),
        sa.Column("triggered_rules", _json_type(), nullable=False),
        sa.Column("top_risk_factors", _json_type(), nullable=False),
        sa.Column("explanation_summary", sa.Text(), nullable=False),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("transaction_pk"),
    )
    op.create_index("ix_fraud_predictions_risk_score", "fraud_predictions", ["risk_score"])
    op.create_index("ix_fraud_predictions_risk_tier", "fraud_predictions", ["risk_tier"])

    op.create_table(
        "fraud_alerts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("alert_code", sa.String(length=40), nullable=False),
        sa.Column(
            "transaction_pk",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transactions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("prediction_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fraud_predictions.id"), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("assigned_to", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("analyst_feedback", sa.String(length=40), nullable=True),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("alert_code"),
        sa.UniqueConstraint("transaction_pk"),
    )
    op.create_index("ix_fraud_alerts_status", "fraud_alerts", ["status"])

    op.create_table(
        "investigation_notes",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "alert_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("fraud_alerts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("author_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("action_taken", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "dead_letter_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("source_topic", sa.String(length=100), nullable=False),
        sa.Column("raw_payload", _json_type(), nullable=False),
        sa.Column("error_type", sa.String(length=80), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("pipeline_run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("pipeline_runs.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_retried_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("user_email", sa.String(length=255), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=60), nullable=False),
        sa.Column("resource_id", sa.String(length=100), nullable=True),
        sa.Column("details", _json_type(), nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("dead_letter_events")
    op.drop_table("investigation_notes")
    op.drop_table("fraud_alerts")
    op.drop_table("fraud_predictions")
    op.drop_table("transaction_features")
    op.drop_table("transactions")
    op.drop_table("model_versions")
    op.drop_table("fraud_rules")
    op.drop_table("pipeline_runs")
    op.drop_table("datasets")
    op.drop_table("users")
