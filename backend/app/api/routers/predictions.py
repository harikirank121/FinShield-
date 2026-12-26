"""On-demand fraud risk scoring and prediction lookup API."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.entities import FraudPrediction, Transaction, User
from backend.app.schemas.api import TransactionIngestRequest
from ml.features import compute_single_features
from pipelines.batch_etl import build_account_history, get_active_model_and_scorer, load_active_rules

router = APIRouter(prefix="/predictions", tags=["Predictions"])


@router.post("/score")
def score_transaction_preview(
    payload: TransactionIngestRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Score a transaction payload in-memory without persisting to the ledger."""
    settings = get_settings()
    tx_dict = payload.model_dump()
    if not tx_dict.get("transaction_timestamp"):
        tx_dict["transaction_timestamp"] = datetime.now(timezone.utc)

    history = build_account_history(db, tx_dict["account_id"], tx_dict["transaction_timestamp"])
    features = compute_single_features(tx_dict, history)
    active_model, scorer = get_active_model_and_scorer(db)
    rules = load_active_rules(db)
    result = scorer.score_transaction(
        tx_dict,
        features,
        rules=rules,
        medium_threshold=settings.ALERT_RISK_THRESHOLD,
        high_threshold=settings.HIGH_RISK_THRESHOLD,
    )
    return {
        "model_version": active_model.version_tag if active_model else "heuristic_fallback",
        "features": features,
        **result,
    }


@router.get("/{transaction_id}")
def get_prediction_by_tx_id(
    transaction_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    row = db.execute(
        select(FraudPrediction)
        .join(Transaction, Transaction.id == FraudPrediction.transaction_pk)
        .where(Transaction.transaction_id == transaction_id)
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction not found")
    return {
        "id": str(row.id),
        "transaction_id": transaction_id,
        "ml_probability": row.ml_probability,
        "rule_score": row.rule_score,
        "risk_score": row.risk_score,
        "risk_tier": row.risk_tier,
        "triggered_rules": row.triggered_rules,
        "top_risk_factors": row.top_risk_factors,
        "explanation_summary": row.explanation_summary,
        "scored_at": row.scored_at.isoformat(),
    }
