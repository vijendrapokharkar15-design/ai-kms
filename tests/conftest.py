"""Test setup: every test run uses a fresh, separate database (kms_test).

Your real data in the `kms` database is never touched by tests.
"""

import os

TEST_DB = "kms_test"
os.environ["POSTGRES_DB"] = TEST_DB  # must be set before the app is imported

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
