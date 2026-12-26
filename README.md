# FinShield — Real-Time Financial Fraud Detection and Risk Intelligence System

**FinShield** is an end-to-end, production-oriented financial transaction processing, streaming risk scoring, and fraud intelligence platform. It ingests public and synthetic financial transactions, performs schema validation, deterministic missing-value imputation, idempotent deduplication, and causal feature engineering, evaluates transactions through configurable rules and leakage-free Scikit-learn classification models (0–100 explainable risk scores), persists lineage-tracked records in PostgreSQL, and surfaces live alerts and analyst investigation workflows in a React dashboard.

> **Safety & Compliance Notice:** FinShield uses exclusively public or synthetic financial transaction datasets. It does not connect to live banking networks, never automatically blocks real customer payments, and treats automated flags as advisory risk intelligence requiring human analyst review.

---

## Architecture & Documentation

- [Project Plan](PROJECT_PLAN.md)
- [Fraud Research & Problem Definition](RESEARCH.md)
- [Requirements Specification](REQUIREMENTS.md)
- [System Architecture](ARCHITECTURE.md)
- [Database Schema & Lineage](DATABASE_SCHEMA.md)
- [Development Report](DEVELOPMENT_REPORT.md)

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite, Tailwind CSS, Recharts, Lucide Icons |
| **Backend** | Python 3.10/3.11, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, PyJWT |
| **Database** | PostgreSQL 16 |
| **Streaming** | Apache Kafka 3.8 (KRaft mode), Python `confluent-kafka` producer/consumer, DLQ |
| **Batch & Orchestration** | Apache Spark (`pyspark==3.5.3`), Apache Airflow (`2.10.4`) |
| **Machine Learning** | Scikit-learn (`1.5.2`), `imbalanced-learn` (train-only SMOTE), Pandas, NumPy |
| **Infrastructure & Tests** | Docker, Docker Compose, Pytest, HTTPX |

---

## Quick Start — Docker Compose (Recommended)

1. **Create environment configuration:**
   ```bash
   cp .env.example .env
   ```
   *(Review and update `JWT_SECRET_KEY` and passwords before any shared deployment.)*

2. **Start core services (PostgreSQL, Kafka, FastAPI Backend, Kafka Stream Worker, React Frontend):**
   ```bash
   docker compose up --build -d
   ```

3. **Access the platform:**
   - **React Dashboard:** http://localhost:3000
   - **FastAPI Interactive Docs (Swagger):** http://localhost:8000/docs
   - **Backend Health Check:** http://localhost:8000/health

4. **Optional Batch & Orchestration Profiles:**
   - Run the PySpark windowed feature job:
     ```bash
     docker compose --profile batch up --build spark-batch
     ```
   - Start Apache Airflow standalone UI (port 8080):
     ```bash
     docker compose --profile orchestration up -d airflow
     ```

5. **Demo Credentials (local environment only):**
   - **Admin:** `admin@finshield.io` / `ChangeMeAdmin123!`
   - **Analyst:** `analyst@finshield.io` / `ChangeMeAnalyst123!`
   - **Viewer:** `viewer@finshield.io` / `ChangeMeViewer123!`

---

## Local Development Setup (Without Docker)

### Backend & Pipelines
```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt

# Run Alembic migrations (with PostgreSQL running)
cd backend && alembic upgrade head && cd ..

# Start FastAPI backend
uvicorn backend.app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Run Automated Tests
```bash
pytest -v
```
