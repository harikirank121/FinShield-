"""Shared Pytest fixtures for FinShield backend, ML, and pipeline tests."""

import os
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["KAFKA_ENABLED"] = "false"
os.environ["MODEL_ARTIFACTS_DIR"] = "./tmp_test_artifacts"

from backend.app.core.config import get_settings  # noqa: E402
from backend.app.core import database as db_module  # noqa: E402
from backend.app.core.database import Base, get_db  # noqa: E402
from backend.app.core.security import hash_password  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.models.entities import User  # noqa: E402
from pipelines.batch_etl import load_active_rules  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

    # Point module-level engine/SessionLocal to test in-memory engine during test lifespan
    orig_engine = db_module.engine
    orig_session_local = db_module.SessionLocal
    db_module.engine = engine
    db_module.SessionLocal = TestingSessionLocal

    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        for email, name, pwd, role in [
            ("admin@finshield.io", "Test Admin", "AdminPass123!", "admin"),
            ("analyst@finshield.io", "Test Analyst", "AnalystPass123!", "analyst"),
            ("viewer@finshield.io", "Test Viewer", "ViewerPass123!", "viewer"),
        ]:
            session.add(
                User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password(pwd),
                    role=role,
                )
            )
        session.commit()
        load_active_rules(session)
        yield session
    finally:
        session.close()
        engine.dispose()
        db_module.engine = orig_engine
        db_module.SessionLocal = orig_session_local


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client
    app.dependency_overrides.clear()
