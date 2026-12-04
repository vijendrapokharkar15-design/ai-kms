"""Stage 2a tests: ingestion, idempotency, conflict detection and the review queue."""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.governance.models import AuditLog, Record, RecordRelation, ReviewItem
from app.ingestion import review
from app.ingestion.conflicts import detect_conflicts
from app.ingestion.parser import Section, parse_folder
from app.ingestion.pipeline import ingest_folder, ingest_sections
from app.retrieval.models import RecordEmbedding
from tests.fakes import FakeEmbedder, fake_conflict_checker

CORPUS = Path("eval/corpus")
TEST_PROJECT = "ingest-test"  # separate from the shared "quillmere" handbook fixture


@pytest.fixture()
def session():
    with SessionLocal() as s:
        yield s


def _by_ref(session, project, source_reference):
    return session.execute(select(Record).where(
        Record.project_id == project, Record.source_reference == source_reference)).scalar_one()


# ---------- ingestion ----------

def test_ingest_creates_active_embedded_records(session):
    expected = len(parse_folder(CORPUS))
    stats = ingest_folder(session, CORPUS, FakeEmbedder(), project_id=TEST_PROJECT)
    assert len(stats.created) == expected
    assert stats.embedded == expected

    meals = _by_ref(session, TEST_PROJECT, "fin-expenses-update-2026.md#meals")
    assert meals.lifecycle_status == "active"
    assert meals.content["effective_date"] == "2026-03-01"
    assert meals.category == "fin"
    assert session.get(RecordEmbedding, meals.record_id) is not None
    actions = [a.action for a in session.execute(
        select(AuditLog).where(AuditLog.record_id == meals.record_id)).scalars()]
    assert actions == ["create", "transition", "transition"]


def test_reingest_is_idempotent(session):
    ingest_folder(session, CORPUS, FakeEmbedder(), project_id=TEST_PROJECT)
    stats = ingest_folder(session, CORPUS, FakeEmbedder(), project_id=TEST_PROJECT)
    assert stats.created == [] and stats.updated == []
    assert stats.embedded == 0
    assert len(stats.unchanged) == len(parse_folder(CORPUS))


def test_changed_section_creates_new_version_not_duplicate(session):
    project = "ingest-change-test"
    base = dict(document="x.md", document_title="X Policy", owner="HR", area="hr", section="Rule")
    ingest_sections(session, [Section(**base, effective_date=date(2025, 1, 1), body="Limit is £10.")],
                    FakeEmbedder(), project_id=project)
    stats = ingest_sections(session, [Section(**base, effective_date=date(2025, 1, 1), body="Limit is £20.")],
                            FakeEmbedder(), project_id=project)
    assert len(stats.updated) == 1 and stats.embedded == 1
    rec = _by_ref(session, project, "x.md#rule")
    assert rec.content["body"] == "Limit is £20."
    assert rec.version == 4  # create, validated, active, then the content update


# ---------- conflict detection on the real handbook ----------

PLANTED = {
    ("fin-expenses-policy-2024.md#meals", "fin-expenses-update-2026.md#meals"),
    ("fin-expenses-policy-2024.md#mileage", "fin-expenses-update-2026.md#mileage"),
    ("fin-expenses-policy-2024.md#hotels", "fin-expenses-update-2026.md#hotels"),
    ("it-password-policy-2023.md#password-rules", "sec-information-security-2026.md#passwords"),
    ("it-device-policy.md#lost-devices", "sec-information-security-2026.md#reporting-security-incidents"),
}


def _pairs(session, items):
    return {(session.get(Record, i.older_record_id).source_reference,
             session.get(Record, i.newer_record_id).source_reference) for i in items}


def test_planted_conflicts_are_detected(session):
    project = "conflict-test"
    ingest_folder(session, CORPUS, FakeEmbedder(), project_id=project)
    items = detect_conflicts(session, fake_conflict_checker, project_id=project)
    found = _pairs(session, items)
    assert PLANTED <= found, f"missing: {PLANTED - found}"
    # The 2024 submission deadline is NOT replaced (the update says "no change").
    assert not any(older == "fin-expenses-policy-2024.md#deadlines" for older, _ in found)
    # Nothing is superseded until a human approves.
    assert _by_ref(session, project, "fin-expenses-policy-2024.md#meals").lifecycle_status == "active"
    # Re-running detection does not duplicate review items.
    assert detect_conflicts(session, fake_conflict_checker, project_id=project) == []


# ---------- review queue ----------

def _setup_pair(session, project):
    old = Section(document="old.md", document_title="Old Policy", owner="HR", area="hr",
                  effective_date=date(2024, 1, 1), section="Limit", body="The limit is £50 per day.")
    new = Section(document="new.md", document_title="New Policy", owner="HR", area="hr",
                  effective_date=date(2026, 1, 1), section="Limit",
                  body="This replaces the Old Policy. The limit is £75 per day.")
    ingest_sections(session, [old, new], FakeEmbedder(), project_id=project)
    items = detect_conflicts(session, fake_conflict_checker, project_id=project)
    assert len(items) == 1
    return items[0], _by_ref(session, project, "old.md#limit"), _by_ref(session, project, "new.md#limit")


def test_approve_supersedes_older_record_with_audit(session):
    item, old, new = _setup_pair(session, "review-approve-test")
    review.approve(session, item.review_id, "vijendra", "checked")

    session.refresh(old)
    assert old.lifecycle_status == "superseded"
    assert session.get(RecordRelation, (new.record_id, old.record_id, "supersedes")) is not None
    audit = session.execute(select(AuditLog).where(
        AuditLog.record_id == old.record_id, AuditLog.action == "supersede")).scalar_one()
    assert audit.approved_by == "vijendra"
    assert session.get(ReviewItem, item.review_id).status == "approved"

    with pytest.raises(review.ReviewError):
        review.approve(session, item.review_id, "vijendra")


def test_reject_keeps_both_active(session):
    item, old, new = _setup_pair(session, "review-reject-test")
    review.reject(session, item.review_id, "vijendra", "different topic")
    session.refresh(old)
    assert old.lifecycle_status == "active"
    assert session.get(ReviewItem, item.review_id).status == "rejected"


def test_review_api(client):
    with SessionLocal() as s:
        item, old, _ = _setup_pair(s, "review-api-test")
    pending = client.get("/review").json()
    assert any(p["review_id"] == item.review_id for p in pending)
    r = client.post(f"/review/{item.review_id}/approve", json={"by": "vijendra"})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert client.post(f"/review/{item.review_id}/approve", json={"by": "vijendra"}).status_code == 409
