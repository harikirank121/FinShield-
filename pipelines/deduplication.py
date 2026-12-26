"""Idempotent transaction deduplication utilities."""

from typing import Set
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.entities import Transaction


def is_duplicate_transaction(db: Session, transaction_id: str) -> bool:
    """Check whether a transaction_id has already been persisted in PostgreSQL."""
    stmt = select(Transaction.id).where(Transaction.transaction_id == transaction_id).limit(1)
    return db.execute(stmt).scalar_one_or_none() is not None


def get_existing_transaction_ids(db: Session, candidate_ids: Set[str]) -> Set[str]:
    """Batch-lookup existing transaction IDs for fast idempotent filtering."""
    if not candidate_ids:
        return set()
    stmt = select(Transaction.transaction_id).where(Transaction.transaction_id.in_(candidate_ids))
    return set(db.execute(stmt).scalars().all())
