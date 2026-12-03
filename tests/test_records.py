"""Stage 1 acceptance tests: control records and the governance gate."""

import pytest
from sqlalchemy import text

from app.db import engine

ACTOR = "vijendra"


def knowledge(**overrides):
    body = {
        "record_type": "knowledge",
        "title": "Net vs gross sales",
        "summary": "Reports must use net sales unless stated otherwise.",
        "source": "finance-handbook",
        "epistemic_status": "verified_fact",
        "confidence_score": 0.9,
        "content": {"body": "Net sales = gross sales - returns - discounts."},
        "actor": ACTOR,
        "tags": ["finance"],
    }
    body.update(overrides)
    return body


def create(client, **overrides):
    r = client.post("/records", json=knowledge(**overrides))
    assert r.status_code == 201, r.text
    return r.json()


def move(client, record_id, target, approved_by=None):
    payload = {"target_status": target, "actor": ACTOR, "reason": f"move to {target}"}
    if approved_by:
        payload["approved_by"] = approved_by
    return client.post(f"/records/{record_id}/transition", json=payload)


# ---------- create + validation ----------

@pytest.mark.parametrize("record_type, content, prefix", [
    ("knowledge", {"body": "A fact."}, "KN-"),
    ("decision", {"decision": "Use pgvector", "rationale": "One DB, transactional"}, "DEC-"),
    ("error", {"description": "Mixed up gross and net", "error_category": "data",
               "root_cause": "Ambiguous column name"}, "ERR-"),
    ("lesson", {"lesson": "Always confirm net vs gross", "lesson_class": "reusable_lesson"}, "LES-"),
    ("context_snapshot", {"task": "Monthly sales report", "token_count": 1400}, "CTX-"),
])
def test_every_record_type_can_be_created(client, record_type, content, prefix):
    rec = create(client, record_type=record_type, content=content)
    assert rec["ref"].startswith(prefix)
    assert rec["version"] == 1
    assert rec["lifecycle_status"] == "captured"
    assert rec["validation_status"] == "unverified"


def test_decision_without_rationale_is_rejected(client):
    r = client.post("/records", json=knowledge(record_type="decision", content={"decision": "Do X"}))
    assert r.status_code == 422
    assert "rationale" in r.text


def test_unknown_content_field_is_rejected(client):
    r = client.post("/records", json=knowledge(content={"body": "x", "surprise": 1}))
    assert r.status_code == 422


def test_confidence_must_be_between_0_and_1(client):
    assert client.post("/records", json=knowledge(confidence_score=1.5)).status_code == 422


# ---------- versioning ----------

def test_update_creates_new_version_and_keeps_history(client):
    rec = create(client)
    r = client.patch(f"/records/{rec['record_id']}", json={
        "actor": ACTOR, "reason": "clarify", "summary": "Use NET sales in all reports."})
    assert r.status_code == 200
    assert r.json()["version"] == 2

    history = client.get(f"/records/{rec['record_id']}/history").json()
    assert [v["version"] for v in history] == [1, 2]
    assert history[0]["snapshot"]["summary"] == rec["summary"]
    assert history[1]["snapshot"]["summary"] == "Use NET sales in all reports."


def test_update_with_no_real_change_does_not_create_version(client):
    rec = create(client)
    r = client.patch(f"/records/{rec['record_id']}", json={
        "actor": ACTOR, "reason": "noop", "title": rec["title"]})
    assert r.json()["version"] == 1


def test_stale_expected_version_is_rejected(client):
    rec = create(client)
    client.patch(f"/records/{rec['record_id']}", json={"actor": ACTOR, "reason": "a", "title": "New"})
    r = client.patch(f"/records/{rec['record_id']}", json={
        "actor": ACTOR, "reason": "b", "title": "Newer", "expected_version": 1})
    assert r.status_code == 409


# ---------- lifecycle ----------

def test_illegal_transition_is_rejected(client):
    rec = create(client)
    r = move(client, rec["record_id"], "active")  # captured -> active is not allowed
    assert r.status_code == 409


def test_normal_path_to_active(client):
    rec = create(client)
    assert move(client, rec["record_id"], "validated").json()["validation_status"] == "auto_validated"
    r = move(client, rec["record_id"], "active")
    assert r.status_code == 200
    assert r.json()["lifecycle_status"] == "active"


def test_operational_rule_needs_approval_to_become_active(client):
    rec = create(client, epistemic_status="operational_rule")
    move(client, rec["record_id"], "validated")
    assert move(client, rec["record_id"], "active").status_code == 403
    r = move(client, rec["record_id"], "active", approved_by="human-reviewer")
    assert r.status_code == 200
    assert r.json()["validation_status"] == "human_approved"


def test_permanent_rule_lesson_needs_approval(client):
    rec = create(client, record_type="lesson", epistemic_status="assumption",
                 content={"lesson": "Never send gross figures", "lesson_class": "permanent_rule"})
    move(client, rec["record_id"], "validated")
    assert move(client, rec["record_id"], "active").status_code == 403


def test_editing_an_active_rule_needs_approval(client):
    rec = create(client, epistemic_status="operational_rule")
    move(client, rec["record_id"], "validated")
    move(client, rec["record_id"], "active", approved_by="human-reviewer")
    edit = {"actor": ACTOR, "reason": "tweak", "summary": "Changed rule"}
    assert client.patch(f"/records/{rec['record_id']}", json=edit).status_code == 403
    edit["approved_by"] = "human-reviewer"
    assert client.patch(f"/records/{rec['record_id']}", json=edit).status_code == 200


def test_delete_needs_approval_and_freezes_record(client):
    rec = create(client)
    assert move(client, rec["record_id"], "deleted").status_code == 403
    assert move(client, rec["record_id"], "deleted", approved_by="human-reviewer").status_code == 200
    r = client.patch(f"/records/{rec['record_id']}", json={"actor": ACTOR, "reason": "x", "title": "y"})
    assert r.status_code == 409  # deleted records are frozen
    assert client.get(f"/records/{rec['record_id']}").status_code == 200  # but still kept


def test_cannot_transition_straight_to_superseded(client):
    rec = create(client)
    move(client, rec["record_id"], "validated")
    move(client, rec["record_id"], "active")
    assert move(client, rec["record_id"], "superseded").status_code == 409


# ---------- supersede ----------

def test_supersede_links_old_and_new(client):
    old = create(client)
    r = client.post(f"/records/{old['record_id']}/supersede", json={
        "reason": "policy changed",
        "replacement": knowledge(title="Net sales (2027 policy)"),
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["old"]["lifecycle_status"] == "superseded"
    assert body["new"]["supersedes_id"] == old["record_id"]

    relations = client.get(f"/records/{old['record_id']}/relations").json()
    assert any(rel["relation_type"] == "supersedes" for rel in relations)


def test_supersede_must_keep_record_type(client):
    old = create(client)
    r = client.post(f"/records/{old['record_id']}/supersede", json={
        "reason": "x",
        "replacement": knowledge(record_type="decision", content={"decision": "a", "rationale": "b"}),
    })
    assert r.status_code == 422


# ---------- rollback ----------

def test_rollback_restores_old_content_as_new_version(client):
    rec = create(client)
    rid = rec["record_id"]
    client.patch(f"/records/{rid}", json={"actor": ACTOR, "reason": "bad edit", "summary": "WRONG"})

    no_approval = {"to_version": 1, "actor": ACTOR, "reason": "undo"}
    assert client.post(f"/records/{rid}/rollback", json=no_approval).status_code == 403

    r = client.post(f"/records/{rid}/rollback", json={**no_approval, "approved_by": "human-reviewer"})
    assert r.status_code == 200
    assert r.json()["summary"] == rec["summary"]
    assert r.json()["version"] == 3  # history only grows

    history = client.get(f"/records/{rid}/history").json()
    assert [v["version"] for v in history] == [1, 2, 3]


# ---------- relations ----------

def test_relations_link_lesson_to_error(client):
    err = create(client, record_type="error", content={
        "description": "Used gross", "error_category": "data", "root_cause": "Ambiguous column"})
    les = create(client, record_type="lesson", content={
        "lesson": "Confirm net vs gross", "lesson_class": "reusable_lesson"})
    r = client.post(f"/records/{les['record_id']}/relations", json={
        "target_id": err["record_id"], "relation_type": "derived_from", "actor": ACTOR})
    assert r.status_code == 201
    assert len(client.get(f"/records/{err['record_id']}/relations").json()) == 1


# ---------- audit ----------

def test_every_write_is_audited(client):
    rec = create(client)
    rid = rec["record_id"]
    client.patch(f"/records/{rid}", json={"actor": ACTOR, "reason": "edit", "title": "Edited"})
    move(client, rid, "validated")
    actions = [a["action"] for a in client.get(f"/records/{rid}/audit").json()]
    assert actions == ["create", "update", "transition"]


@pytest.mark.parametrize("sql", [
    "UPDATE audit_log SET actor = 'hacker'",
    "DELETE FROM audit_log",
    "TRUNCATE audit_log",
    "UPDATE record_versions SET changed_by = 'hacker'",
    "DELETE FROM record_versions",
])
def test_history_and_audit_cannot_be_tampered_with_even_by_sql(client, sql):
    create(client)  # make sure rows exist
    with engine.connect() as conn:
        with pytest.raises(Exception, match="append-only"):
            conn.execute(text(sql))
        conn.rollback()
