"""Pipeline health monitoring and Dead-Letter Queue (DLQ) inspection/replay APIs."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.config import get_settings
from backend.app.core.database import check_database_health, get_db
from backend.app.models.entities import DeadLetterEvent, PipelineRun, User
from backend.app.schemas.api import DlqRetryRequest
from backend.app.services.audit_service import record_audit_log
from pipelines.batch_etl import replay_dead_letter_event

router = APIRouter(prefix="/pipeline", tags=["Pipeline Health"])


@router.get("/health")
def get_pipeline_health(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    settings = get_settings()
    db_ok = check_database_health(db)
    runs = db.execute(select(PipelineRun).order_by(desc(PipelineRun.started_at)).limit(20)).scalars().all()

    dlq_counts_raw = db.execute(
        select(DeadLetterEvent.status, func.count(DeadLetterEvent.id)).group_by(DeadLetterEvent.status)
    ).all()
    dlq_summary = {"pending_retry": 0, "reprocessed": 0, "dead_letter": 0}
    for st, cnt in dlq_counts_raw:
        dlq_summary[st] = cnt

    return {
        "database_connected": db_ok,
        "kafka_enabled": settings.KAFKA_ENABLED,
        "kafka_bootstrap_servers": settings.KAFKA_BOOTSTRAP_SERVERS,
        "topics": {
            "raw": settings.KAFKA_TOPIC_RAW,
            "dlq": settings.KAFKA_TOPIC_DLQ,
            "alerts": settings.KAFKA_TOPIC_ALERTS,
        },
        "dlq_summary": dlq_summary,
        "recent_runs": [
            {
                "id": str(r.id),
                "pipeline_name": r.pipeline_name,
                "pipeline_type": r.pipeline_type,
                "status": r.status,
                "records_read": r.records_read,
                "records_processed": r.records_processed,
                "records_deduplicated": r.records_deduplicated,
                "records_dlq": r.records_dlq,
                "latency_ms_avg": r.latency_ms_avg,
                "error_message": r.error_message,
                "started_at": r.started_at.isoformat(),
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
            }
            for r in runs
        ],
    }


@router.get("/dlq")
def list_dlq_events(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = db.execute(select(DeadLetterEvent).order_by(desc(DeadLetterEvent.created_at)).limit(100)).scalars().all()
    return [
        {
            "id": str(e.id),
            "source_topic": e.source_topic,
            "raw_payload": e.raw_payload,
            "error_type": e.error_type,
            "error_message": e.error_message,
            "retry_count": e.retry_count,
            "status": e.status,
            "created_at": e.created_at.isoformat(),
            "last_retried_at": e.last_retried_at.isoformat() if e.last_retried_at else None,
        }
        for e in rows
    ]


@router.post("/dlq/{dlq_id}/retry")
def retry_dlq_event(
    dlq_id: UUID,
    payload: DlqRetryRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    try:
        result = replay_dead_letter_event(db, dlq_id=dlq_id, patched_payload=payload.patched_payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    record_audit_log(
        db,
        action="dlq_event_retried",
        resource_type="dead_letter_event",
        resource_id=str(dlq_id),
        user=current_user,
        details=result,
        ip_address=request.client.host if request.client else None,
    )
    return result
