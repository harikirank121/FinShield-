"""Dataset management API: synthetic generation and public CSV ingestion."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.entities import Dataset, User
from backend.app.schemas.api import SyntheticDatasetRequest
from backend.app.services.audit_service import record_audit_log
from pipelines.batch_etl import ingest_batch_records
from pipelines.public_ingest import parse_public_csv_records
from pipelines.synthetic_generator import generate_synthetic_transactions

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.get("")
def list_datasets(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = db.execute(select(Dataset).order_by(desc(Dataset.created_at))).scalars().all()
    return [
        {
            "id": str(d.id),
            "name": d.name,
            "source_type": d.source_type,
            "file_name": d.file_name,
            "total_rows": d.total_rows,
            "valid_rows": d.valid_rows,
            "invalid_rows": d.invalid_rows,
            "duplicate_rows": d.duplicate_rows,
            "fraud_rows": d.fraud_rows,
            "status": d.status,
            "metadata_json": d.metadata_json,
            "created_at": d.created_at.isoformat(),
        }
        for d in rows
    ]


@router.post("/generate-synthetic", status_code=status.HTTP_201_CREATED)
def create_synthetic_dataset(
    payload: SyntheticDatasetRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    settings = get_settings()
    ds = Dataset(
        name=payload.name,
        source_type="synthetic",
        status="processing",
        metadata_json={"seed": payload.seed, "fraud_rate": payload.fraud_rate},
        created_by=current_user.id,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)

    records = generate_synthetic_transactions(
        count=payload.count,
        fraud_rate=payload.fraud_rate,
        seed=payload.seed,
        inject_invalid_count=payload.inject_invalid_count,
        data_source="synthetic",
    )
    summary = ingest_batch_records(
        db=db,
        records=records,
        pipeline_name=f"synthetic_ingest_{payload.seed}",
        pipeline_type="batch_etl",
        dataset=ds,
        publish_kafka=settings.KAFKA_ENABLED,
    )
    record_audit_log(
        db,
        action="synthetic_dataset_generated",
        resource_type="dataset",
        resource_id=str(ds.id),
        user=current_user,
        details=summary,
        ip_address=request.client.host if request.client else None,
    )
    return {"dataset_id": str(ds.id), **summary}


@router.post("/upload-csv", status_code=status.HTTP_201_CREATED)
async def upload_public_csv(
    request: Request,
    name: str = Form(default="Public CSV Dataset"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only .csv files are supported")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded CSV file is empty")

    ds = Dataset(
        name=name,
        source_type="public_csv",
        file_name=file.filename,
        status="processing",
        metadata_json={"file_size_bytes": len(raw_bytes)},
        created_by=current_user.id,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)

    records = parse_public_csv_records(raw_bytes, max_rows=5000)
    summary = ingest_batch_records(
        db=db,
        records=records,
        pipeline_name=f"public_csv_ingest_{file.filename}",
        pipeline_type="batch_etl",
        dataset=ds,
        publish_kafka=False,
    )
    record_audit_log(
        db,
        action="public_csv_uploaded",
        resource_type="dataset",
        resource_id=str(ds.id),
        user=current_user,
        details={"file_name": file.filename, **summary},
        ip_address=request.client.host if request.client else None,
    )
    return {"dataset_id": str(ds.id), **summary}
