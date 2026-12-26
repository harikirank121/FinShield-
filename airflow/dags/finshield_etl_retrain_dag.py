"""Apache Airflow DAG orchestrating FinShield batch ETL, Spark features, and ML retraining."""

from datetime import datetime, timedelta
import os

from airflow import DAG
from airflow.operators.python import PythonOperator

default_args = {
    "owner": "finshield-data-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}


def task_generate_and_ingest_batch(**context):
    import sys

    sys.path.insert(0, "/opt/finshield")
    from backend.app.core.database import SessionLocal
    from pipelines.batch_etl import ingest_batch_records
    from pipelines.synthetic_generator import generate_synthetic_transactions

    db = SessionLocal()
    try:
        records = generate_synthetic_transactions(count=100, fraud_rate=0.08, seed=404)
        summary = ingest_batch_records(
            db=db,
            records=records,
            pipeline_name="airflow_scheduled_batch_etl",
            pipeline_type="batch_etl",
            publish_kafka=False,
        )
        print(f"Airflow batch ingestion summary: {summary}")
    finally:
        db.close()


def task_evaluate_and_retrain_model(**context):
    import sys
    import pandas as pd
    from sqlalchemy import select

    sys.path.insert(0, "/opt/finshield")
    from backend.app.core.config import get_settings
    from backend.app.core.database import SessionLocal
    from backend.app.models.entities import ModelVersion, Transaction
    from ml.trainer import train_fraud_model

    settings = get_settings()
    db = SessionLocal()
    try:
        txs = db.execute(select(Transaction).where(Transaction.is_known_fraud.is_not(None))).scalars().all()
        if len(txs) < 60:
            print("Skipping scheduled retrain: fewer than 60 labeled transactions.")
            return

        df = pd.DataFrame(
            [
                {
                    "transaction_id": t.transaction_id,
                    "account_id": t.account_id,
                    "amount": float(t.amount),
                    "channel": t.channel,
                    "merchant_category": t.merchant_category,
                    "country": t.country,
                    "home_country": t.home_country,
                    "device_id": t.device_id,
                    "account_balance_before": float(t.account_balance_before) if t.account_balance_before else None,
                    "account_balance_after": float(t.account_balance_after) if t.account_balance_after else None,
                    "is_known_fraud": t.is_known_fraud,
                    "transaction_timestamp": t.transaction_timestamp.isoformat(),
                }
                for t in txs
            ]
        )
        metrics = train_fraud_model(df=df, artifacts_dir=settings.artifacts_path, algorithm="random_forest")
        mv = ModelVersion(
            version_tag=metrics["version_tag"],
            algorithm=metrics["algorithm"],
            artifact_path=metrics["artifact_path"],
            feature_columns=metrics["feature_columns"],
            hyperparameters=metrics["hyperparameters"],
            train_samples=metrics["train_samples"],
            test_samples=metrics["test_samples"],
            fraud_rate_train=metrics["fraud_rate_train"],
            fraud_rate_test=metrics["fraud_rate_test"],
            roc_auc=metrics["roc_auc"],
            pr_auc=metrics["pr_auc"],
            f1_score=metrics["f1_score"],
            precision_score=metrics["precision_score"],
            recall_score=metrics["recall_score"],
            confusion_matrix=metrics["confusion_matrix"],
            is_active=False,
        )
        db.add(mv)
        db.commit()
        print(f"Airflow scheduled retrain registered model {mv.version_tag} (PR-AUC={mv.pr_auc})")
    finally:
        db.close()


with DAG(
    dag_id="finshield_batch_etl_and_retrain",
    default_args=default_args,
    description="Scheduled batch transaction ingestion, feature pipeline, and leakage-free model evaluation",
    schedule_interval="0 */6 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["finshield", "fraud", "etl", "ml"],
) as dag:
    ingest_task = PythonOperator(
        task_id="batch_transaction_etl",
        python_callable=task_generate_and_ingest_batch,
    )

    retrain_task = PythonOperator(
        task_id="leakage_free_model_retrain",
        python_callable=task_evaluate_and_retrain_model,
    )

    ingest_task >> retrain_task
