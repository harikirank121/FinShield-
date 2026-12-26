# Database Schema & Data Lineage Design (`DATABASE_SCHEMA.md`)

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ FRAUD_ALERTS : "assigned_to"
    USERS ||--o{ INVESTIGATION_NOTES : "authored_by"
    USERS ||--o{ AUDIT_LOGS : "performed_by"
    DATASETS ||--o{ TRANSACTIONS : "ingested_from"
    DATASETS ||--o{ MODEL_VERSIONS : "trained_on"
    PIPELINE_RUNS ||--o{ TRANSACTIONS : "processed_by"
    PIPELINE_RUNS ||--o{ DEAD_LETTER_EVENTS : "captured_in"
    TRANSACTIONS ||--|| TRANSACTION_FEATURES : "has_features"
    TRANSACTIONS ||--o{ FRAUD_PREDICTIONS : "scored_by"
    MODEL_VERSIONS ||--o{ FRAUD_PREDICTIONS : "produced"
    TRANSACTIONS ||--o| FRAUD_ALERTS : "triggers"
    FRAUD_PREDICTIONS ||--o| FRAUD_ALERTS : "justifies"
    FRAUD_ALERTS ||--o{ INVESTIGATION_NOTES : "has_notes"
```

---

## 2. Table Specifications (PostgreSQL)

### 2.1 `users`
Stores authenticated platform operators with RBAC roles.
- `id` (UUID, PK)
- `email` (VARCHAR(255), UNIQUE, NOT NULL)
- `full_name` (VARCHAR(120), NOT NULL)
- `hashed_password` (VARCHAR(255), NOT NULL)
- `role` (VARCHAR(20), NOT NULL: `admin` | `analyst` | `viewer`)
- `is_active` (BOOLEAN, DEFAULT true)
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.2 `datasets`
Tracks ingested public CSVs and generated synthetic batches for data lineage.
- `id` (UUID, PK)
- `name` (VARCHAR(150), NOT NULL)
- `source_type` (VARCHAR(40): `synthetic` | `public_csv` | `stream`)
- `file_name` (VARCHAR(255), NULLABLE)
- `total_rows` (INTEGER, DEFAULT 0)
- `valid_rows` (INTEGER, DEFAULT 0)
- `invalid_rows` (INTEGER, DEFAULT 0)
- `duplicate_rows` (INTEGER, DEFAULT 0)
- `fraud_rows` (INTEGER, DEFAULT 0)
- `status` (VARCHAR(30): `pending` | `processing` | `completed` | `failed`)
- `metadata_json` (JSONB)
- `created_by` (UUID, FK -> `users.id`, NULLABLE)
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.3 `pipeline_runs`
Records execution telemetry for streaming consumers, batch ETL, Spark jobs, and Airflow DAGs.
- `id` (UUID, PK)
- `pipeline_name` (VARCHAR(100), NOT NULL)
- `pipeline_type` (VARCHAR(40): `kafka_stream` | `batch_etl` | `spark_features` | `ml_training`)
- `status` (VARCHAR(30): `running` | `completed` | `degraded` | `failed`)
- `records_read` (INTEGER, DEFAULT 0)
- `records_processed` (INTEGER, DEFAULT 0)
- `records_deduplicated` (INTEGER, DEFAULT 0)
- `records_dlq` (INTEGER, DEFAULT 0)
- `latency_ms_avg` (DOUBLE PRECISION, DEFAULT 0)
- `error_message` (TEXT, NULLABLE)
- `started_at` (TIMESTAMPTZ, NOT NULL)
- `finished_at` (TIMESTAMPTZ, NULLABLE)

### 2.4 `transactions`
Canonical validated transaction ledger with idempotent unique constraint.
- `id` (UUID, PK)
- `transaction_id` (VARCHAR(100), UNIQUE, NOT NULL) — business idempotency key
- `dataset_id` (UUID, FK -> `datasets.id`, NULLABLE)
- `pipeline_run_id` (UUID, FK -> `pipeline_runs.id`, NULLABLE)
- `account_id` (VARCHAR(80), NOT NULL, INDEX)
- `counterparty_id` (VARCHAR(80), NULLABLE)
- `amount` (NUMERIC(14, 2), NOT NULL)
- `currency` (VARCHAR(10), NOT NULL, DEFAULT `'USD'`)
- `transaction_type` (VARCHAR(40), NOT NULL) — `CARD_PURCHASE` | `TRANSFER` | `CASH_OUT` | `PAYMENT` | `WIRE`
- `channel` (VARCHAR(30), NOT NULL) — `web` | `mobile` | `pos` | `atm` | `api`
- `merchant_id` (VARCHAR(80), NULLABLE)
- `merchant_category` (VARCHAR(60), NOT NULL)
- `country` (VARCHAR(10), NOT NULL)
- `home_country` (VARCHAR(10), NOT NULL)
- `device_id` (VARCHAR(100), NULLABLE)
- `ip_address` (VARCHAR(45), NULLABLE)
- `account_balance_before` (NUMERIC(14, 2), NULLABLE)
- `account_balance_after` (NUMERIC(14, 2), NULLABLE)
- `is_known_fraud` (BOOLEAN, NULLABLE) — ground-truth label from public/synthetic/confirmed source only
- `data_source` (VARCHAR(40), NOT NULL)
- `imputed_fields` (JSONB, DEFAULT `'[]'`) — lineage of missing-value imputations
- `transaction_timestamp` (TIMESTAMPTZ, NOT NULL, INDEX)
- `ingested_at` (TIMESTAMPTZ, NOT NULL)

### 2.5 `transaction_features`
Engineered features computed per transaction for ML scoring and auditability.
- `id` (UUID, PK)
- `transaction_pk` (UUID, UNIQUE, FK -> `transactions.id` ON DELETE CASCADE)
- `amount_log` (DOUBLE PRECISION, NOT NULL)
- `amount_to_avg_ratio` (DOUBLE PRECISION, NOT NULL)
- `tx_count_1h` (INTEGER, NOT NULL)
- `tx_count_24h` (INTEGER, NOT NULL)
- `tx_amount_24h` (DOUBLE PRECISION, NOT NULL)
- `time_since_last_tx_sec` (DOUBLE PRECISION, NOT NULL)
- `is_night_tx` (INTEGER, NOT NULL)
- `is_weekend` (INTEGER, NOT NULL)
- `country_mismatch` (INTEGER, NOT NULL)
- `new_device_flag` (INTEGER, NOT NULL)
- `balance_drain_ratio` (DOUBLE PRECISION, NOT NULL)
- `channel_risk_index` (DOUBLE PRECISION, NOT NULL)
- `merchant_risk_index` (DOUBLE PRECISION, NOT NULL)
- `computed_at` (TIMESTAMPTZ, NOT NULL)

### 2.6 `fraud_rules`
Configurable rule definitions managed via Settings UI / Admin API.
- `id` (UUID, PK)
- `rule_code` (VARCHAR(60), UNIQUE, NOT NULL)
- `name` (VARCHAR(120), NOT NULL)
- `description` (TEXT, NOT NULL)
- `condition_field` (VARCHAR(80), NOT NULL)
- `operator` (VARCHAR(20), NOT NULL: `gt` | `gte` | `lt` | `eq` | `in`)
- `threshold_value` (VARCHAR(80), NOT NULL)
- `risk_weight` (INTEGER, NOT NULL) — contribution points (0–100)
- `severity` (VARCHAR(20), NOT NULL: `low` | `medium` | `high`)
- `is_active` (BOOLEAN, DEFAULT true)
- `updated_at` (TIMESTAMPTZ, NOT NULL)

### 2.7 `model_versions`
Registry of trained Scikit-learn fraud classification models.
- `id` (UUID, PK)
- `version_tag` (VARCHAR(50), UNIQUE, NOT NULL)
- `algorithm` (VARCHAR(80), NOT NULL)
- `training_dataset_id` (UUID, FK -> `datasets.id`, NULLABLE)
- `artifact_path` (VARCHAR(255), NOT NULL)
- `feature_columns` (JSONB, NOT NULL)
- `hyperparameters` (JSONB, NOT NULL)
- `train_samples` (INTEGER, NOT NULL)
- `test_samples` (INTEGER, NOT NULL)
- `fraud_rate_train` (DOUBLE PRECISION, NOT NULL)
- `fraud_rate_test` (DOUBLE PRECISION, NOT NULL)
- `roc_auc` (DOUBLE PRECISION, NOT NULL)
- `pr_auc` (DOUBLE PRECISION, NOT NULL)
- `f1_score` (DOUBLE PRECISION, NOT NULL)
- `precision_score` (DOUBLE PRECISION, NOT NULL)
- `recall_score` (DOUBLE PRECISION, NOT NULL)
- `confusion_matrix` (JSONB, NOT NULL)
- `is_active` (BOOLEAN, DEFAULT false)
- `trained_at` (TIMESTAMPTZ, NOT NULL)

### 2.8 `fraud_predictions`
Risk scoring results with full explainability payload.
- `id` (UUID, PK)
- `transaction_pk` (UUID, UNIQUE, FK -> `transactions.id` ON DELETE CASCADE)
- `model_version_id` (UUID, FK -> `model_versions.id`, NULLABLE)
- `ml_probability` (DOUBLE PRECISION, NOT NULL)
- `rule_score` (DOUBLE PRECISION, NOT NULL)
- `risk_score` (DOUBLE PRECISION, NOT NULL, INDEX) — calibrated 0.0 to 100.0
- `risk_tier` (VARCHAR(20), NOT NULL, INDEX) — `low` | `medium` | `high`
- `triggered_rules` (JSONB, DEFAULT `'[]'`)
- `top_risk_factors` (JSONB, DEFAULT `'[]'`) — explainable feature contributions
- `explanation_summary` (TEXT, NOT NULL)
- `scored_at` (TIMESTAMPTZ, NOT NULL)

### 2.9 `fraud_alerts`
Actionable alerts generated for Medium/High risk transactions (advisory, never auto-blocking payments).
- `id` (UUID, PK)
- `alert_code` (VARCHAR(40), UNIQUE, NOT NULL)
- `transaction_pk` (UUID, UNIQUE, FK -> `transactions.id` ON DELETE CASCADE)
- `prediction_id` (UUID, FK -> `fraud_predictions.id`, NOT NULL)
- `severity` (VARCHAR(20), NOT NULL: `medium` | `high`)
- `status` (VARCHAR(30), NOT NULL, INDEX: `open` | `under_review` | `confirmed_fraud` | `false_positive` | `escalated` | `dismissed`)
- `assigned_to` (UUID, FK -> `users.id`, NULLABLE)
- `analyst_feedback` (VARCHAR(40), NULLABLE)
- `resolution_summary` (TEXT, NULLABLE)
- `created_at` (TIMESTAMPTZ, NOT NULL)
- `updated_at` (TIMESTAMPTZ, NOT NULL)
- `resolved_at` (TIMESTAMPTZ, NULLABLE)

### 2.10 `investigation_notes`
Chronological analyst audit trail per alert.
- `id` (UUID, PK)
- `alert_id` (UUID, FK -> `fraud_alerts.id` ON DELETE CASCADE)
- `author_id` (UUID, FK -> `users.id`, NOT NULL)
- `note` (TEXT, NOT NULL)
- `action_taken` (VARCHAR(40), NOT NULL)
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.11 `dead_letter_events`
Captures malformed or transiently failed events for inspection and replay.
- `id` (UUID, PK)
- `source_topic` (VARCHAR(100), NOT NULL)
- `raw_payload` (JSONB, NOT NULL)
- `error_type` (VARCHAR(80), NOT NULL)
- `error_message` (TEXT, NOT NULL)
- `retry_count` (INTEGER, DEFAULT 0)
- `status` (VARCHAR(30), NOT NULL: `pending_retry` | `reprocessed` | `dead_letter`)
- `pipeline_run_id` (UUID, FK -> `pipeline_runs.id`, NULLABLE)
- `created_at` (TIMESTAMPTZ, NOT NULL)
- `last_retried_at` (TIMESTAMPTZ, NULLABLE)

### 2.12 `audit_logs`
Security and compliance audit log for API mutations.
- `id` (UUID, PK)
- `user_id` (UUID, FK -> `users.id`, NULLABLE)
- `user_email` (VARCHAR(255), NULLABLE)
- `action` (VARCHAR(80), NOT NULL)
- `resource_type` (VARCHAR(60), NOT NULL)
- `resource_id` (VARCHAR(100), NULLABLE)
- `details` (JSONB, DEFAULT `'{}'`)
- `ip_address` (VARCHAR(45), NULLABLE)
- `created_at` (TIMESTAMPTZ, NOT NULL, INDEX)
