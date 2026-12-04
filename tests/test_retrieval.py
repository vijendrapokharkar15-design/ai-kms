"""Stage 2b tests: hybrid search, the context builder, the API and the RAG agent."""

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.evaluation import run_baseline
from app.evaluation.dataset import load_golden_set
from app.governance.models import Record
from app.retrieval.context import build_context
from app.retrieval.deps import get_embedder
from app.retrieval.search import hybrid_search
from tests.fakes import FakeEmbedder
from tests.test_evaluation import FakeClient

PROJECT = "quillmere"


@pytest.fixture()
def session():
    with SessionLocal() as s:
        yield s


def test_superseded_sections_are_never_retrieved(handbook, session):
    hits = hybrid_search(session, "daily meal allowance when travelling", handbook, k=8, project_id=PROJECT)
    docs_sections = [(h.document, h.section) for h in hits]
    assert ("fin-expenses-update-2026.md", "Meals") in docs_sections
    assert ("fin-expenses-policy-2024.md", "Meals") not in docs_sections

    old = session.execute(select(Record).where(
        Record.project_id == PROJECT,
        Record.source_reference == "fin-expenses-policy-2024.md#meals")).scalar_one()
    assert old.lifecycle_status == "superseded"


def test_unchanged_old_sections_stay_retrievable(handbook, session):
    hits = hybrid_search(session, "deadline to submit expense claims", handbook, k=8, project_id=PROJECT)
    assert any(h.document == "fin-expenses-policy-2024.md" and h.section == "Deadlines" for h in hits)


def test_keyword_search_contributes_exact_terms(handbook, session):
    hits = hybrid_search(session, "forklift licence renewal", handbook, k=5, project_id=PROJECT)
    assert hits[0].document == "ops-warehouse-safety.md"
    assert "keyword" in hits[0].signals


def test_context_respects_budget_and_saves_snapshot(handbook, session):
    pkg = build_context(session, "How many days of annual leave do I get?", handbook,
                        budget=400, project_id=PROJECT)
    assert 0 < pkg.tokens <= 400
    assert pkg.hits and pkg.snapshot_ref.startswith("CTX-")
    snap = session.execute(select(Record).where(Record.ref == pkg.snapshot_ref)).scalar_one()
    assert snap.record_type == "context_snapshot"
    assert snap.content["record_ids_used"] == pkg.record_ids
    assert snap.content["token_count"] == pkg.tokens


def test_tiny_budget_drops_sections(handbook, session):
    big = build_context(session, "expenses hotel mileage meals", handbook, budget=2000,
                        project_id=PROJECT, save_snapshot=False)
    small = build_context(session, "expenses hotel mileage meals", handbook, budget=150,
                          project_id=PROJECT, save_snapshot=False)
    assert len(small.hits) < len(big.hits)
    assert small.dropped


def test_search_and_context_api(handbook, client):
    client.app.dependency_overrides[get_embedder] = lambda: handbook
    try:
        r = client.get("/search", params={"q": "remote working warehouse", "project_id": PROJECT})
        assert r.status_code == 200 and r.json()
        r = client.post("/context", json={"task": "Can warehouse staff work from home?",
                                          "project_id": PROJECT, "budget": 600})
        body = r.json()
        assert r.status_code == 200
        assert body["tokens"] <= 600 and body["snapshot_ref"].startswith("CTX-")
        assert "hr-remote-working.md" in body["documents"]
    finally:
        client.app.dependency_overrides.clear()


def test_rag_agent_offline_run(handbook, tmp_path, monkeypatch):
    monkeypatch.setattr(run_baseline, "RESULTS_DIR", tmp_path)
    tasks, _, _ = load_golden_set()
    out = run_baseline.main(["--agent", "rag", "--runs", "1", "--budget", "1000"],
                            client=FakeClient(tasks), embedder=FakeEmbedder())
    s = out["summary"]
    assert out["meta"]["agent"] == "rag"
    assert s["avg_context_tokens"] <= 1000
    assert s["primary_source_hit_pct"] is not None
    assert all(r["snapshot_ref"] for r in out["results"])
    report = (out["out_dir"] / "report.md").read_text(encoding="utf-8")
    assert "Retrieval: primary source found" in report
    print("\\nfake-embedder primary hit:", s["primary_source_hit_pct"], "missed:", s["missed_primary_tasks"])
