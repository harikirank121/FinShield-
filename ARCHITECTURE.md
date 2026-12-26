# System Architecture (`ARCHITECTURE.md`)

## 1. Architectural Overview

FinShield follows a decoupled, event-driven layered architecture separating **Data Ingestion & Streaming**, **Batch & Feature Processing**, **Hybrid ML + Rule Risk Scoring**, **Transactional Persistence**, **API Services**, and **Real-Time Visualization**.

```mermaid
flowchart LR
    subgraph Sources["1. Data Sources"]
        CSV["Public CSV Datasets\n(ULB / PaySim / Standard)"]
        SYN["Synthetic Transaction\nGenerator"]
        API_IN["REST Ingestion API"]
    end

    subgraph Streaming["2. Streaming & Validation Layer"]
        PROD["Kafka Producer"]
        K_RAW["Kafka Topic:\nfinshield.transactions.raw"]
        CONS["Python Stream Consumer\n(Validate, Impute, Dedup, Enrich)"]
        K_DLQ["Kafka DLQ Topic:\nfinshield.transactions.dlq"]
        K_ALERT["Kafka Alert Topic:\nfinshield.alerts.generated"]
    end

    subgraph Intelligence["3. Hybrid Risk Engine"]
        RULES["Configurable Rule Engine"]
        ML["Scikit-Learn Model\n(Versioned + Explainable)"]
        SCORER["Unified Risk Scorer\n(0-100, Low/Med/High)"]
    end

    subgraph Storage["4. Persistence & Lineage"]
        PG[("PostgreSQL\nTransactions, Features, Predictions,\nAlerts, DLQ, Audit & Lineage")]
    end

    subgraph Batch["5. Batch & Orchestration"]
        SPARK["Apache Spark (PySpark)\nWindowed Feature & Batch ETL"]
        AIRFLOW["Apache Airflow\nScheduled ETL & Retrain DAGs"]
    end

    subgraph Serving["6. Application & UI"]
        FASTAPI["FastAPI Backend\n(JWT Auth, RBAC, Analytics, SSE)"]
        REACT["React + Tailwind + Recharts\nFinTech Intelligence Dashboard"]
    end

    CSV --> PROD
    SYN --> PROD
    API_IN --> PROD
    PROD --> K_RAW
    K_RAW --> CONS
    CONS -- "Invalid / Transient Fail" --> K_DLQ
    K_DLQ --> PG
    CONS --> RULES
    CONS --> ML
    RULES --> SCORER
    ML --> SCORER
    SCORER --> PG
    SCORER -- "Med/High Alert" --> K_ALERT
    AIRFLOW --> SPARK
    SPARK <--> PG
    AIRFLOW --> ML
    PG <--> FASTAPI
    FASTAPI <--> REACT
```

---

## 2. Data Flow & Idempotency Lifecycle

```mermaid
sequenceDiagram
    participant Producer as Producer / API
    participant Kafka as Kafka (raw)
    participant Consumer as Stream Consumer
    participant Dedup as Idempotency Check
    participant RulesML as Rules + ML Engine
    participant DB as PostgreSQL
    participant UI as React Dashboard

    Producer->>Kafka: Publish TransactionEvent (tx_id, payload)
    Kafka->>Consumer: Poll batch
    Consumer->>Consumer: Schema validate + impute missing fields
    alt Invalid Schema / Corrupt Payload
        Consumer->>DB: Write dead_letter_events (status=pending_retry/failed)
        Consumer->>Kafka: Publish to finshield.transactions.dlq
    else Valid Payload
        Consumer->>Dedup: Check transaction_id in DB
        alt Already Processed
            Dedup-->>Consumer: Skip (idempotent no-op)
        else New Transaction
            Consumer->>Consumer: Compute real-time behavioral features
            Consumer->>RulesML: Evaluate rules + ML model + feature attributions
            RulesML-->>Consumer: risk_score (0-100), tier, explanations
            Consumer->>DB: Atomic insert (transaction, features, prediction, alert if Med/High)
            UI->>DB: Fetch live updates via FastAPI / SSE
        end
    end
```

---

## 3. Leakage-Free ML Training & Versioning Architecture

1. **Dataset Extraction:** Historical labeled transactions (public datasets, synthetic ground truth, and analyst-confirmed feedback) are extracted in chronological order.
2. **Temporal / Stratified Split First:** Data is split into **Training (70%)**, **Validation (15%)**, and **Holdout Evaluation (15%)** *before* any scaling, imputation fitting, or imbalance resampling.
3. **Fit-on-Train-Only Preprocessing:** `SimpleImputer`, `StandardScaler`, and class-imbalance handling (class weighting / SMOTE inside training folds only) are fitted strictly on the training partition.
4. **Evaluation on Untouched Natural Distribution:** Validation and holdout test sets retain their true fraud prevalence; models are scored via **PR-AUC**, **ROC-AUC**, **F1**, **Precision**, **Recall**, and **Confusion Matrix**.
5. **Model Registry:** Trained `joblib` artifacts and metadata are stored and registered in PostgreSQL (`model_versions`), supporting safe promotion and rollback.

---

## 4. Component Responsibilities

| Component | Path | Responsibility |
| :--- | :--- | :--- |
| **Backend API** | `backend/app/` | FastAPI application, JWT auth, RBAC, Pydantic validation, SQLAlchemy ORM, Alembic migrations, analytics, SSE stream, report exports, audit logging. |
| **Data Pipelines** | `pipelines/` | Synthetic transaction generator, public CSV adapter, schema validator, missing-value handler, deduplicator, Kafka producer/consumer, DLQ handler, retry worker. |
| **ML & Risk Engine** | `ml/` | Feature engineering (shared between training & inference), configurable rule engine, leakage-free trainer, explainability calculator, unified 0–100 scorer. |
| **Spark Jobs** | `spark/` | PySpark batch ETL and sliding-window velocity feature aggregation jobs writing back to PostgreSQL/Parquet. |
| **Airflow DAGs** | `airflow/dags/` | Scheduled batch ingestion/ETL, Spark feature refresh, and model evaluation/retraining DAGs. |
| **Frontend UI** | `frontend/` | React 18 + Vite + Tailwind CSS + Recharts SPA with 12 operational views backed exclusively by live API endpoints. |
| **Infrastructure** | `docker-compose.yml` | Reproducible multi-container topology (PostgreSQL 16, Kafka KRaft, Backend, Stream Consumer, Spark, Airflow, Frontend). |

---

## 5. Technology Stack & Pinned Compatibility Baseline

- **Python:** 3.10 / 3.11
- **Backend:** `fastapi==0.115.6`, `uvicorn[standard]==0.34.0`, `sqlalchemy==2.0.36`, `alembic==1.14.0`, `psycopg2-binary==2.9.10`, `pydantic==2.10.4`, `pydantic-settings==2.7.0`, `pyjwt==2.10.1`, `passlib[bcrypt]==1.7.4`, `bcrypt==4.0.1`
- **Data & ML:** `pandas==2.2.3`, `numpy==1.26.4`, `scikit-learn==1.5.2`, `imbalanced-learn==0.12.4`, `joblib==1.4.2`
- **Streaming & Batch:** `confluent-kafka==2.6.1` (with pure-Python fallback / `kafka-python-ng` or clean adapter for local/unit tests), `pyspark==3.5.3`
- **Testing:** `pytest==8.3.4`, `httpx==0.28.1`
- **Frontend:** React `18.3.1`, Vite `6.0.x`, Tailwind CSS `3.4.x`, Recharts `2.15.x`, Lucide React `0.468.x`, Axios `1.7.x`
