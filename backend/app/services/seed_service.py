"""Initial demo bootstrapper: RBAC users, default rules, baseline dataset & model."""

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.core.security import hash_password
from backend.app.models.entities import Dataset, ModelVersion, Transaction, User
from ml.trainer import train_fraud_model
from pipelines.batch_etl import ingest_batch_records, load_active_rules
from pipelines.synthetic_generator import generate_synthetic_transactions

logger = get_logger(__name__)


def seed_initial_state(db: Session) -> None:
    """
    Idempotently ensure default demo users, configurable fraud rules,
    a baseline ML model, and initial synthetic transactions exist on startup.
    """
    settings = get_settings()

    # 1. Seed demo RBAC users if missing
    demo_users = [
        (settings.SEED_ADMIN_EMAIL, "FinShield Administrator", settings.SEED_ADMIN_PASSWORD, "admin"),
        (settings.SEED_ANALYST_EMAIL, "Senior Fraud Analyst", settings.SEED_ANALYST_PASSWORD, "analyst"),
        (settings.SEED_VIEWER_EMAIL, "Risk Observer", settings.SEED_VIEWER_PASSWORD, "viewer"),
    ]
    admin_user = None
    for email, full_name, pwd, role in demo_users:
        existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if not existing:
            user = User(
                email=email,
                full_name=full_name,
                hashed_password=hash_password(pwd),
                role=role,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            if role == "admin":
                admin_user = user
        elif role == "admin":
            admin_user = existing

    # 2. Ensure default fraud rules exist
    load_active_rules(db)

    # 3. Train baseline model if no ModelVersion exists
    model_count = db.execute(select(func.count(ModelVersion.id))).scalar_one()
    if model_count == 0:
        logger.info("Training initial baseline fraud detection model")
        train_records = generate_synthetic_transactions(count=800, fraud_rate=0.09, seed=2026)
        train_df = pd.DataFrame(train_records)
        metrics = train_fraud_model(
            train_df,
            artifacts_dir=settings.artifacts_path,
            algorithm="random_forest",
            use_smote=True,
            version_tag="v1_baseline_rf",
        )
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
            is_active=True,
        )
        db.add(mv)
        db.commit()

    # 4. Ingest initial synthetic transactions if empty
    tx_count = db.execute(select(func.count(Transaction.id))).scalar_one()
    if tx_count == 0:
        logger.info("Seeding initial synthetic transaction stream into PostgreSQL")
        ds = Dataset(
            name="Initial Synthetic Baseline Stream",
            source_type="synthetic",
            status="processing",
            metadata_json={"seed": 77, "fraud_rate": 0.08},
            created_by=admin_user.id if admin_user else None,
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)

        records = generate_synthetic_transactions(
            count=160,
            fraud_rate=0.09,
            seed=77,
            inject_invalid_count=2,
        )
        ingest_batch_records(
            db=db,
            records=records,
            pipeline_name="initial_bootstrap_etl",
            pipeline_type="batch_etl",
            dataset=ds,
            publish_kafka=False,
        )
