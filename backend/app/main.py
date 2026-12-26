"""FinShield FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.routers import (
    alerts,
    analytics,
    auth,
    datasets,
    models,
    pipeline,
    predictions,
    reports,
    rules,
    transactions,
    users,
)
from backend.app.core import database as db_core
from backend.app.core.config import get_settings
from backend.app.core.database import Base, check_database_health
from backend.app.core.logging import configure_logging, get_logger
from backend.app.services.seed_service import seed_initial_state

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing FinShield database schema and baseline state")
    Base.metadata.create_all(bind=db_core.engine)
    db = db_core.SessionLocal()
    try:
        seed_initial_state(db)
    finally:
        db.close()
    yield
    logger.info("Shutting down FinShield API service")


app = FastAPI(
    title="FinShield — Real-Time Financial Fraud Detection & Risk Intelligence API",
    version="1.0.0",
    description=(
        "Production-oriented financial transaction processing, streaming risk scoring, "
        "explainable fraud detection, and analyst alert investigation platform."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled exception on {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error occurred while processing request."},
    )


@app.get("/health", tags=["Health"])
def health_check():
    db = db_core.SessionLocal()
    try:
        db_ok = check_database_health(db)
    finally:
        db.close()
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "database": "connected" if db_ok else "disconnected",
    }


prefix = settings.API_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(transactions.router, prefix=prefix)
app.include_router(predictions.router, prefix=prefix)
app.include_router(alerts.router, prefix=prefix)
app.include_router(analytics.router, prefix=prefix)
app.include_router(datasets.router, prefix=prefix)
app.include_router(models.router, prefix=prefix)
app.include_router(pipeline.router, prefix=prefix)
app.include_router(reports.router, prefix=prefix)
app.include_router(rules.router, prefix=prefix)
app.include_router(users.router, prefix=prefix)
