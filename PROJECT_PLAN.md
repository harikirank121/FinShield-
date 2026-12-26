# FinShield — Project Plan & Implementation Roadmap

## 1. Executive Summary

FinShield is a real-time financial fraud detection and risk intelligence platform designed to bridge the gap between high-throughput transaction ingestion, explainable machine learning scoring, and human-in-the-loop analyst investigation.

## 2. Milestones & Deliverables

| Milestone | Scope | Key Deliverables | Target Commit |
| :--- | :--- | :--- | :--- |
| **M1: Repository & Initial Setup** | Git initialization, remote setup on `main`, branch creation (`feature/core-development`), `.gitignore`, `README.md`, `PROJECT_PLAN.md` | Initial repo pushed to GitHub | `chore: initialize FinShield repository` |
| **M2: Research, Requirements & Architecture** | Credible fraud incident & ML challenge research, functional/non-functional requirements, architecture & DFD diagrams, PostgreSQL ER/schema design | `RESEARCH.md`, `REQUIREMENTS.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md` | `docs: define project requirements and architecture` |
| **M3: Backend & Database Core** | FastAPI project scaffold, environment config (`.env.example`), SQLAlchemy models, Alembic migrations, JWT auth & RBAC, audit logging, health checks | `backend/`, `alembic/`, initial Pytest suite | `feat: initialize backend and PostgreSQL transaction schema` |
| **M4: Data Engineering (Core Pipeline)** | Synthetic & public dataset ingestion, schema validation, missing value handling, deduplication, feature engineering, Kafka producer/consumer, DLQ, retries, idempotency | `pipelines/`, Kafka producer/consumer, minimal verified pipeline | `feat: add transaction ingestion, validation, and Kafka pipeline` |
| **M5: Fraud Detection & Risk Scoring** | Configurable rule engine, leakage-free train/eval split, imbalance handling, Scikit-learn models, model versioning, 0–100 explainable risk scores, alert generation, analyst feedback | `ml/`, model registry, scoring service, unit tests | `feat: implement fraud detection and risk scoring` |
| **M6: Backend APIs & Reporting** | Transaction, prediction, risk analysis, alert triage, investigation, dataset management, CSV/JSON report export, pipeline health, and model monitoring endpoints | Complete FastAPI router suite & Pytest coverage | `feat: expose transaction and analytics APIs` |
| **M7: Batch & Distributed Processing** | Apache Spark batch/micro-batch feature & scoring jobs and Apache Airflow DAGs for scheduled retraining and ETL orchestration | `spark/`, `airflow/dags/` | `feat: build batch and streaming data pipelines` |
| **M8: Frontend FinTech Dashboard** | React + Tailwind + Recharts app with auth, overview, live monitor, transaction detail, alerts, risk analysis, investigation, datasets, model metrics, pipeline health, reports, settings | `frontend/` connected to live FastAPI endpoints | `feat: implement fraud intelligence dashboard` |
| **M9: Docker Infrastructure & Docs** | Full multi-service `docker-compose.yml` (Postgres, Kafka, Backend, Consumer, Spark, Airflow, Frontend) and execution documentation | `docker-compose.yml`, Dockerfiles, updated `README.md` | `chore: configure Docker infrastructure` |
| **M10: End-to-End Verification & Report** | Live pipeline run (ingestion -> Kafka -> scoring -> Postgres -> dashboard), full Pytest run, `DEVELOPMENT_REPORT.md`, push to `feature/core-development`, PR/merge readiness | `DEVELOPMENT_REPORT.md`, verified E2E run | `docs: add development report and verification results` |

## 3. Branching & Git Strategy

- `main`: Protected baseline branch; receives verified, reviewed milestones.
- `feature/core-development`: Active integration branch for Phase 1 core system development.
- Every milestone is verified (tests/lint/sanity checks, `git status`, `git diff`, secret check) before committing and pushing.
