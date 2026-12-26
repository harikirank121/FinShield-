# System Requirements Specification (`REQUIREMENTS.md`)

## 1. Scope & Safety Boundaries

FinShield is a real-time financial transaction processing, fraud risk scoring, and analyst intelligence system built strictly for public or synthetic transaction datasets.

- **Non-Production Banking Boundary:** The system shall NOT connect to live banking networks, payment processors, or card networks, and shall NOT automatically block or decline real customer payments.
- **Advisory Risk Semantics:** Model and rule outputs represent *suspected risk scores (0–100)* and *alerts for review*, never confirmed fraud without an explicit ground-truth label or analyst confirmation.

---

## 2. User Roles & Permissions (RBAC)

| Role | Capabilities |
| :--- | :--- |
| **Admin** | Full access: manage users/settings, trigger dataset ingestion & model training, edit fraud rules, triage alerts, export reports, view audit logs & pipeline health. |
| **Analyst** | Monitor live transactions, inspect explainable risk scores, triage/claim/resolve fraud alerts, add investigation notes, submit feedback labels, generate reports, view model & pipeline health. |
| **Viewer** | Read-only access to Overview dashboard, transaction logs, risk analytics, model performance, and pipeline status (cannot modify rules, alert statuses, or users). |

---

## 3. Functional Requirements

### FR-01: Authentication & Security
- JWT-based authentication (`POST /api/v1/auth/login`, `POST /api/v1/auth/register` restricted or admin-controlled, `GET /api/v1/auth/me`).
- Password hashing using secure salted hashing (`bcrypt` / `PBKDF2-SHA256`).
- Every state-changing endpoint records an immutable entry in `audit_logs`.

### FR-02: Dataset Ingestion & Synthetic Generation
- Support uploading/ingesting public CSV datasets (standard FinShield schema, PaySim-mapped, or ULB-mapped) and generating configurable synthetic transaction streams (volume, fraud rate, fraud scenario mix).
- Track dataset metadata (`datasets` table): source type, row counts, valid/invalid counts, schema profile, and status.

### FR-03: Data Validation, Cleaning, Deduplication & DLQ
- Validate every incoming transaction against strict Pydantic/JSON schema rules (required `transaction_id`, positive `amount`, ISO currency, valid timestamp, non-empty `account_id`, valid channel/type).
- Handle missing non-critical fields deterministically (e.g., default device/country/merchant category imputation with tracked `imputed_fields` lineage).
- Deduplicate transactions idempotently using unique `transaction_id` / `idempotency_key` before persistence and scoring.
- Route malformed or unparseable events to a **Dead-Letter Queue (`dead_letter_events` table and Kafka DLQ topic `finshield.transactions.dlq`)** with error reason, raw payload, and retry counter.
- Support bounded retries with exponential backoff for transient processing failures.

### FR-04: Streaming & Batch Pipelines
- **Kafka Streaming:** Producer publishes validated or raw transaction events to `finshield.transactions.raw`; Python consumer validates, enriches features, scores via ML/Rule engine, persists to PostgreSQL, and publishes high-risk notifications to `finshield.alerts.generated` (or failures to `finshield.transactions.dlq`).
- **Batch Processing (Apache Spark):** PySpark job computes historical/windowed aggregations (account rolling transaction counts, spend velocity, z-score deviations) and batch-scores datasets cleanly.
- **Orchestration (Apache Airflow):** DAGs schedule periodic batch ETL, Spark feature aggregation, and model evaluation/retraining workflows.

### FR-05: Feature Engineering
- Compute real-time and batch behavioral features per transaction without future data leakage:
  - `amount_log`, `amount_to_avg_ratio`, `tx_count_1h`, `tx_count_24h`, `tx_amount_24h`
  - `time_since_last_tx_sec`, `is_night_tx`, `is_weekend`
  - `country_mismatch`, `new_device_flag`, `balance_drain_ratio`
  - `channel_risk_index`, `merchant_risk_index`

### FR-06: Hybrid Fraud Detection & Explainable Risk Scoring
- **Configurable Rule Engine:** Admin-manageable rules stored in PostgreSQL (e.g., high-amount threshold, velocity burst, rapid balance drain, international/new-device combination) with configurable weights and enable/disable toggles.
- **Machine Learning Models:** Scikit-learn pipeline (`StandardScaler` + `LogisticRegression` / `RandomForestClassifier` / `HistGradientBoostingClassifier` or `GradientBoostingClassifier`) trained with:
  - Strict train/validation/test split (temporal or stratified *before* any resampling/scaling to prevent data leakage).
  - Class imbalance handling (`class_weight="balanced"` and/or train-only SMOTE/undersampling inside training folds only).
  - Model versioning (`model_versions` table) recording hyperparameters, feature list, training dataset ID, ROC-AUC, PR-AUC, F1, Precision, Recall, and artifact path.
- **Unified Risk Output:**
  - Score `0` to `100` combining calibrated ML probability and rule severity.
  - Tier classification: **Low** (`0–39`), **Medium** (`40–69`), **High** (`70–100`).
  - Explainability payload: top contributing ML features (direction + contribution weight) and triggered rule names/descriptions.

### FR-07: Alert Generation & Analyst Investigation Workflow
- Automatically generate `fraud_alerts` for Medium and High risk predictions (configurable threshold).
- Alert workflow states: `open` -> `under_review` -> `confirmed_fraud` | `false_positive` | `escalated` | `dismissed`.
- Analysts can assign alerts, attach investigation notes, and submit ground-truth feedback linked back to the transaction for future evaluation and retraining.

### FR-08: Backend REST APIs & Real-Time Updates
- Complete FastAPI endpoints for Auth, Transactions, Predictions/Scoring, Rules, Alerts, Investigations, Analytics, Datasets, Models, Pipeline Health, Reports (CSV/JSON), and Audit Logs.
- Server-Sent Events (SSE) or WebSocket / polling stream endpoint for live dashboard updates.

### FR-09: Frontend FinTech Dashboard
- Responsive React + Tailwind CSS + Recharts application implementing all 12 required views:
  1. Login & Authentication
  2. Overview Dashboard (KPI cards, risk volume trends, tier distribution, recent high-risk alerts)
  3. Live Transaction Monitoring (real-time stream controls, synthetic stream trigger, search/filter)
  4. Transaction Details (metadata, engineered features, ML + rule explainability breakdown, lineage)
  5. Fraud Alert Management (queue, status updates, assignment, bulk/single triage)
  6. Risk Analysis (hourly/channel/merchant heatmaps, score distribution histograms, rule hit analytics)
  7. Fraud Investigation (case workbench, timeline, analyst notes, disposition feedback)
  8. Dataset Management (CSV upload, synthetic dataset generator, ingestion history)
  9. Model Performance (active model version, PR-AUC/ROC-AUC/F1/Confusion matrix, version comparison, retrain trigger)
  10. Pipeline Health (Kafka consumer lag/status, DLQ inspector & retry, pipeline run logs, Postgres health)
  11. Report Generation (downloadable CSV/JSON risk & compliance reports by date/tier)
  12. Settings (fraud rule CRUD/toggles, alert thresholds, user profile/RBAC management)

---

## 4. Non-Functional Requirements

- **NFR-01 Idempotency:** Re-processing the same `transaction_id` shall not create duplicate `transactions`, `fraud_predictions`, or `fraud_alerts` rows.
- **NFR-02 Reproducibility:** Entire multi-service stack starts via `docker compose up --build` using `.env.example` defaults with zero manual secrets required for local demo mode.
- **NFR-03 Security & Hygiene:** No hardcoded secrets; `.env`, virtual environments, `node_modules`, and generated large files excluded via `.gitignore`.
- **NFR-04 Testability:** Automated Pytest suite covering validation, deduplication, leakage-free ML pipeline, risk scoring, RBAC auth, and API integration.
- **NFR-05 Observability:** Structured JSON logging with correlation IDs (`transaction_id`, `pipeline_run_id`) and explicit `pipeline_runs` + `dead_letter_events` telemetry.
