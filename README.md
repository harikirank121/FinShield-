# FinShield — Real-Time Financial Fraud Detection and Risk Intelligence System

**FinShield** is an end-to-end, production-oriented financial transaction processing, streaming risk scoring, and fraud intelligence platform. It ingests public and synthetic financial transactions, performs schema validation, deduplication, and feature engineering, evaluates transactions through configurable rules and explainable machine learning models (0–100 risk score), persists lineage-tracked records in PostgreSQL, and surfaces live alerts and analyst investigation workflows in a React dashboard.

> **Safety & Compliance Notice:** FinShield uses exclusively public or synthetic financial transaction datasets. It does not connect to live banking networks, never automatically blocks real customer payments, and treats automated flags as risk intelligence requiring human analyst review.

## Key Capabilities

- **Streaming & Batch Data Engineering:** Apache Kafka ingestion, dead-letter queue (DLQ) routing, retry logic, idempotent writes, Apache Spark feature pipelines, and Apache Airflow batch orchestration.
- **Explainable Fraud Detection:** Hybrid rule-based + Scikit-learn classification models with class-imbalance handling, leakage-free temporal/stratified splitting, 0–100 risk scoring, Low/Medium/High classification, and per-prediction feature contribution explanations.
- **FastAPI Backend & RBAC:** JWT authentication, role-based access control (`admin`, `analyst`, `viewer`), transaction ingestion/query APIs, alert triage, investigation workflows, dataset management, report generation, and audit logging.
- **Real-Time FinTech Dashboard:** Responsive React + Tailwind CSS + Recharts interface displaying live database metrics, transaction streams, risk distributions, model performance, pipeline health, and analyst investigation tools.

## Technology Stack

- **Frontend:** React.js, Vite, Tailwind CSS, Recharts
- **Backend:** Python 3.11, FastAPI, SQLAlchemy, Alembic, Pydantic
- **Database:** PostgreSQL 16
- **Streaming & Processing:** Apache Kafka (KRaft), Python consumers, Apache Spark (PySpark), Pandas, NumPy
- **Machine Learning:** Scikit-learn
- **Batch Orchestration:** Apache Airflow
- **Infrastructure & Testing:** Docker, Docker Compose, Pytest

## Documentation

- [Project Plan](PROJECT_PLAN.md)
- [Requirements Specification](REQUIREMENTS.md) *(Milestone 2)*
- [System Architecture](ARCHITECTURE.md) *(Milestone 2)*
- [Database Schema](DATABASE_SCHEMA.md) *(Milestone 2)*
- [Fraud Research & Problem Statement](RESEARCH.md) *(Milestone 2)*

## Quick Start (Preview)

```bash
cp .env.example .env
docker compose up --build
```

Detailed installation, local development, and testing instructions will be finalized alongside the implementation milestones.
