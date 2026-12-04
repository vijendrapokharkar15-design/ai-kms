"""Test setup: every test run uses a fresh, separate database (kms_test).

Your real data in the `kms` database is never touched by tests.
"""

import os

TEST_DB = "kms_test"
os.environ["POSTGRES_DB"] = TEST_DB  # must be set before the app is imported
os.environ["DATABASE_URL"] = ""      # never run tests against a hosted database

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()


def _admin_url() -> str:
    s = get_settings()
    return (f"postgresql+psycopg://{s.postgres_user}:{s.postgres_password}"
            f"@{s.postgres_host}:{s.postgres_port}/postgres")


@pytest.fixture(scope="session", autouse=True)
def fresh_test_database():
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB}"))
    admin.dispose()

    cfg = Config("alembic.ini")
    cfg.attributes["database_url"] = get_settings().database_url
    command.upgrade(cfg, "head")
    yield


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def handbook():
    """The real handbook ingested into project "quillmere", with planted conflicts approved,
    exactly as a user would do it. Uses offline fakes for embeddings and the conflict check."""
    from pathlib import Path

    from app.db import SessionLocal
    from app.ingestion import review
    from app.ingestion.conflicts import detect_conflicts
    from app.ingestion.pipeline import ingest_folder
    from tests.fakes import FakeEmbedder, fake_conflict_checker

    embedder = FakeEmbedder()
    with SessionLocal() as session:
        ingest_folder(session, Path("eval/corpus"), embedder, project_id="quillmere")
        for item in detect_conflicts(session, fake_conflict_checker, project_id="quillmere"):
            session.refresh(item)
            if item.status == "pending":
                review.approve(session, item.review_id, "test-reviewer")
    return embedder
