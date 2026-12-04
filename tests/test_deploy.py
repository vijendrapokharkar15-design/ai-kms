"""Demo part 2: hosted database settings, secrets, the live-mode access code and the daily cap."""

from pathlib import Path

import pytest

from app.config import Settings, get_settings, normalise_database_url
from demo import data

ROOT = Path(__file__).resolve().parents[1]
ASK = str(ROOT / "demo/pages/1_Ask.py")


# ---------- database URL ----------

@pytest.mark.parametrize("given, expected", [
    ("postgresql://u:p@ep-x.neon.tech/neondb?sslmode=require",
     "postgresql+psycopg://u:p@ep-x.neon.tech/neondb?sslmode=require"),
    ("postgres://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
    ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
])
def test_database_url_is_normalised_for_psycopg(given, expected):
    assert normalise_database_url(given) == expected


def test_database_url_overrides_local_settings(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@ep-x.neon.tech/neondb?sslmode=require")
    assert Settings().database_url.startswith("postgresql+psycopg://u:p@ep-x.neon.tech")
    monkeypatch.setenv("DATABASE_URL", "")              # empty means: use the local POSTGRES_* settings
    assert Settings().database_url.endswith("/kms_test")


def test_tests_never_use_a_hosted_database():
    assert get_settings().postgres_db == "kms_test"
    assert "kms_test" in get_settings().database_url


# ---------- secrets ----------

def test_secrets_are_copied_into_env_without_overriding(monkeypatch):
    from demo.ui import load_secrets_into_env
    monkeypatch.delenv("DEMO_X", raising=False)
    monkeypatch.setenv("DEMO_Y", "already set")
    copied = load_secrets_into_env({"DEMO_X": "from secrets", "DEMO_Y": "ignored", "section": {"a": 1}})
    import os
    assert copied == ["DEMO_X"]
    assert os.environ["DEMO_X"] == "from secrets" and os.environ["DEMO_Y"] == "already set"
    monkeypatch.delenv("DEMO_X")


# ---------- access code and daily cap ----------

def test_access_code(monkeypatch):
    monkeypatch.delenv("DEMO_ACCESS_CODE", raising=False)
    assert data.access_code_ok(None)                       # local: no code configured
    monkeypatch.setenv("DEMO_ACCESS_CODE", "quillmere-demo")
    assert not data.access_code_ok(None)
    assert not data.access_code_ok("wrong")
    assert data.access_code_ok(" quillmere-demo ")


def test_daily_limit_parsing(monkeypatch):
    monkeypatch.delenv("DEMO_DAILY_LIMIT", raising=False)
    assert data.daily_limit() is None
    monkeypatch.setenv("DEMO_DAILY_LIMIT", "50")
    assert data.daily_limit() == 50
    monkeypatch.setenv("DEMO_DAILY_LIMIT", "lots")
    assert data.daily_limit() is None


def test_live_answers_are_counted_per_day(handbook):
    from app.evaluation.dataset import load_golden_set
    from tests.fakes import FakeEmbedder
    from tests.test_evaluation import FakeClient
    tasks = load_golden_set()[0]
    before = data.live_used_today()
    data.live_answer(tasks[0].question, "tools", client=FakeClient(tasks), embedder=FakeEmbedder())
    data.live_answer(tasks[0].question, "naive", client=FakeClient(tasks))  # naive is counted too
    assert data.live_used_today() == before + 2


@pytest.fixture()
def openai_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    get_settings.cache_clear()
    yield
    monkeypatch.delenv("OPENAI_API_KEY")
    get_settings.cache_clear()


def _live(at):
    at.sidebar.radio[0].set_value("Live").run()
    return at


def test_live_mode_is_locked_by_access_code(monkeypatch, openai_key, handbook):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("DEMO_ACCESS_CODE", "quillmere-demo")
    at = _live(AppTest.from_file(ASK, default_timeout=60).run())
    assert not at.exception
    assert [t.label for t in at.text_input] == ["Access code"]
    assert "Ask" not in [b.label for b in at.button]

    at.text_input[0].input("wrong").run()
    at.button[0].click().run()
    assert any("not right" in e.value for e in at.error)

    at.text_input[0].input("quillmere-demo").run()
    at.button[0].click().run()
    assert "Ask" in [b.label for b in at.button]          # unlocked


def test_live_mode_stops_at_daily_limit(monkeypatch, openai_key, handbook):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("DEMO_ACCESS_CODE", raising=False)
    monkeypatch.setenv("DEMO_DAILY_LIMIT", "0")
    at = _live(AppTest.from_file(ASK, default_timeout=60).run())
    assert not at.exception
    assert any("daily limit" in w.value for w in at.warning)
    assert "Ask" not in [b.label for b in at.button]
