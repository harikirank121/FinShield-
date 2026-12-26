"""Model performance monitoring, training, and versioning endpoints."""

from datetime import datetime, timezone
from uuid import UUID

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.entities import ModelVersion, PipelineRun, Transaction, User
from backend.app.schemas.api import TrainModelRequest
from backend.app.services.audit_service import record_audit_log
from ml.trainer import train_fraud_model

router = APIRouter(prefix="/models", tags=["Model Performance"])


def _serialize_model(m: ModelVersion) -> dict:
    return {
        "id": str(m.id),
        "version_tag": m.version_tag,
        "algorithm": m.algorithm,
        "training_dataset_id": str(m.training_dataset_id) if m.training_dataset_id else None,
        "artifact_path": m.artifact_path,
        "feature_columns": m.feature_columns,
        "hyperparameters": m.hyperparameters,
        "train_samples": m.train_samples,
        "test_samples": m.test_samples,
        "fraud_rate_train": m.fraud_rate_train,
        "fraud_rate_test": m.fraud_rate_test,
        "roc_auc": m.roc_auc,
        "pr_auc": m.pr_auc,
        "f1_score": m.f1_score,
        "precision_score": m.precision_score,
        "recall_score": m.recall_score,
        "confusion_matrix": m.confusion_matrix,
        "is_active": m.is_active,
        "trained_at": m.trained_at.isoformat(),
    }


@router.get("")
def list_models(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = db.execute(select(ModelVersion).order_by(desc(ModelVersion.trained_at))).scalars().all()
    return [_serialize_model(m) for m in rows]


@router.post("/train", status_code=status.HTTP_201_CREATED)
def trigger_model_training(
    payload: TrainModelRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    settings = get_settings()
    run = PipelineRun(
        pipeline_name=f"ml_train_{payload.algorithm}",
        pipeline_type="ml_training",
        status="running",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    stmt = select(Transaction).where(Transaction.is_known_fraud.is_not(None))
    if payload.dataset_id:
        stmt = stmt.where(Transaction.dataset_id == payload.dataset_id)
    txs = db.execute(stmt).scalars().all()

    if len(txs) < 40:
        run.status = "failed"
        run.error_message = "Insufficient labeled transactions (<40) for training."
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least 40 labeled transactions are required in database to train a model.",
        )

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
                "account_balance_before": float(t.account_balance_before) if t.account_balance_before is not None else None,
                "account_balance_after": float(t.account_balance_after) if t.account_balance_after is not None else None,
                "is_known_fraud": t.is_known_fraud,
                "transaction_timestamp": t.transaction_timestamp.isoformat(),
            }
            for t in txs
        ]
    )

    try:
        metrics = train_fraud_model(
            df=df,
            artifacts_dir=settings.artifacts_path,
            algorithm=payload.algorithm,
            use_smote=payload.use_smote,
            test_size=payload.test_size,
        )
    except ValueError as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if payload.activate:
        db.execute(update(ModelVersion).values(is_active=False))

    mv = ModelVersion(
        version_tag=metrics["version_tag"],
        algorithm=metrics["algorithm"],
        training_dataset_id=payload.dataset_id,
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
        is_active=payload.activate,
    )
    db.add(mv)

    run.records_read = len(txs)
    run.records_processed = len(txs)
    run.status = "completed"
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(mv)

    record_audit_log(
        db,
        action="model_trained",
        resource_type="model_version",
        resource_id=mv.version_tag,
        user=current_user,
        details={"algorithm": mv.algorithm, "pr_auc": mv.pr_auc, "roc_auc": mv.roc_auc},
        ip_address=request.client.host if request.client else None,
    )
    return _serialize_model(mv)


@router.post("/{model_id}/activate")
def activate_model_version(
    model_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    mv = db.execute(select(ModelVersion).where(ModelVersion.id == model_id)).scalar_one_or_none()
    if not mv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found")

    db.execute(update(ModelVersion).values(is_active=False))
    mv.is_active = True
    db.commit()
    db.refresh(mv)
    record_audit_log(
        db,
        action="model_activated",
        resource_type="model_version",
        resource_id=mv.version_tag,
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return _serialize_model(mv)
