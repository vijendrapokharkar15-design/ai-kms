"""Stage 3a tests: holdout set, error capture, recurring patterns, review and the errors API."""

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.evaluation import run_baseline
from app.evaluation.dataset import CORPUS_DIR, TRAP_TYPES, load_golden_set, resolve_task_set
from app.governance.models import Record
from app.learning import review
from app.learning.capture import HoldoutGuardError, capture, mistakes_from_results
from app.learning.deps import get_classifier
from app.retrieval.deps import get_embedder
from app.retrieval.search import hybrid_search
from tests.fakes import FakeEmbedder, fake_classifier
from tests.test_evaluation import FakeClient

PROJECT = "learning-test"


@pytest.fixture()
def session():
    with SessionLocal() as s:
        yield s


def _row(task_id, question, answer, label, run=1):
    return {"task_id": task_id, "run": run, "question": question, "answer": answer,
            "expected_answer": "expected", "label": label, "retrieved_refs": []}


def _results(rows, set_name="golden", runs=3):
    return {"meta": {"golden_set_name": set_name, "runs": runs}, "results": rows}


ROWS = [
    # boundary mistakes on two different tasks, failed in all 3 runs
    *[_row("T28", "Laptop £3,000 including VAT, who approves?", "Department head.", "incorrect", r) for r in (1, 2, 3)],
    *[_row("T29", "Who approves £30,000 including VAT?", "Finance Director and CEO.", "incorrect", r) for r in (1, 2, 3)],
    # over-refusal on two tasks
    *[_row("T23", "Warehouse remote work?", "The handbook does not cover this.", "incorrect", r) for r in (1, 2, 3)],
    *[_row("T27", "Remote work from Spain?", "The handbook does not cover this.", "incorrect", r) for r in (1, 2, 3)],
    # date mistake
    *[_row("T33", "Express order at 15:30 Monday?", "Tuesday.", "incorrect", r) for r in (1, 2, 3)],
    # failed only once in 3 runs: noise, not captured
    _row("T09", "Meal allowance?", "£50", "incorrect", 1),
    _row("T09", "Meal allowance?", "£75", "correct", 2),
    _row("T09", "Meal allowance?", "£75", "correct", 3),
]


# ---------- holdout set ----------

def test_holdout_set_is_well_formed():
    name, path = resolve_task_set("holdout")
    tasks, sha, _ = load_golden_set(path)
    golden, golden_sha, _ = load_golden_set()
    assert name == "holdout" and len(tasks) >= 15 and sha != golden_sha
    assert len({t.id for t in tasks}) == len(tasks)
    assert not {t.id for t in tasks} & {t.id for t in golden}
    for t in tasks:
        assert t.trap_type in TRAP_TYPES
        assert all((CORPUS_DIR / d).exists() for d in t.source_docs)
    assert {t.error_pattern for t in tasks} >= {"threshold_boundary", "vat_conversion",
                                                 "date_arithmetic", "over_refusal"}


def test_runner_can_use_holdout_set(tmp_path, monkeypatch):
    monkeypatch.setattr(run_baseline, "RESULTS_DIR", tmp_path)
    tasks, _, _ = load_golden_set(resolve_task_set("holdout")[1])
    out = run_baseline.main(["--set", "holdout", "--runs", "1"], client=FakeClient(tasks))
    assert out["meta"]["golden_set_name"] == "holdout"
    assert out["out_dir"].name.endswith("_holdout")
    assert out["summary"]["answers"] == len(tasks)


# ---------- capture ----------

def test_capture_merges_recurring_patterns(session):
    mistakes = mistakes_from_results(_results(ROWS), "run-a")
    assert sorted(m.occurrence.split(":")[1] for m in mistakes) == ["T23", "T27", "T28", "T29", "T33"]

    result = capture(session, mistakes, fake_classifier, FakeEmbedder(), project_id=PROJECT)
    assert len(result.created) == 3          # boundary, over-refusal, date
    assert len(result.merged) == 2           # T29 joins T28's error, T27 joins T23's error

    errors = review.list_errors(session, "captured", PROJECT)
    by_cat = {e.content["error_category"]: e for e in errors}
    assert by_cat["threshold_boundary"].content["recurrence_count"] == 2
    assert {o.split(":")[1] for o in by_cat["over_refusal"].content["occurrences"]} == {"T23", "T27"}
    assert errors[0].content["recurrence_count"] == 2  # most frequent first
    assert by_cat["over_refusal"].lifecycle_status == "captured"
    assert by_cat["over_refusal"].epistemic_status == "assumption"


def test_capture_is_idempotent(session):
    project = "learning-idem"
    mistakes = mistakes_from_results(_results(ROWS), "run-b")
    capture(session, mistakes, fake_classifier, FakeEmbedder(), project_id=project)
    again = capture(session, mistakes, fake_classifier, FakeEmbedder(), project_id=project)
    assert again.created == [] and again.merged == [] and len(again.skipped) == 5


def test_same_pattern_in_a_later_run_counts_as_recurrence(session):
    project = "learning-recur"
    capture(session, mistakes_from_results(_results(ROWS), "run-1"), fake_classifier, FakeEmbedder(), project_id=project)
    later = capture(session, mistakes_from_results(_results(ROWS), "run-2"), fake_classifier, FakeEmbedder(),
                    project_id=project)
    assert later.created == [] and len(later.merged) == 5
    boundary = [e for e in review.list_errors(session, None, project)
                if e.content["error_category"] == "threshold_boundary"][0]
    assert boundary.content["recurrence_count"] == 4


def test_holdout_results_are_refused_for_learning():
    with pytest.raises(HoldoutGuardError):
        mistakes_from_results(_results(ROWS, set_name="holdout"), "run-h")


def test_errors_never_appear_in_knowledge_search(handbook, session):
    capture(session, mistakes_from_results(_results(ROWS), "run-s"), fake_classifier, handbook,
            project_id="quillmere")
    hits = hybrid_search(session, "handbook does not cover remote work", handbook, k=20, project_id="quillmere")
    types = {session.get(Record, h.record_id).record_type for h in hits}
    assert types == {"knowledge"}


# ---------- human review ----------

def test_review_edit_validate_reject(session):
    project = "learning-review"
    capture(session, mistakes_from_results(_results(ROWS), "run-r"), fake_classifier, FakeEmbedder(),
            project_id=project)
    errors = {e.content["error_category"]: e for e in review.list_errors(session, "captured", project)}

    boundary = errors["threshold_boundary"]
    version_before = boundary.version
    edited = review.edit(session, boundary.ref, "vijendra",
                         root_cause="Reads 'up to and including' as 'below' at the exact limit")
    assert edited.version == version_before + 1
    assert edited.content["root_cause"].startswith("Reads 'up to and including'")
    validated = review.validate(session, boundary.ref, "vijendra")
    assert validated.lifecycle_status == "validated"
    assert validated.validation_status == "human_approved"
    with pytest.raises(review.ReviewError):
        review.validate(session, boundary.ref, "vijendra")

    rejected = review.reject(session, errors["date_arithmetic"].ref, "vijendra", "judge was wrong")
    assert rejected.lifecycle_status == "archived"

    with pytest.raises(review.ReviewError):
        review.edit(session, errors["over_refusal"].ref, "vijendra", category="not-a-category")


def test_errors_api_report_and_merge(client):
    client.app.dependency_overrides[get_classifier] = lambda: fake_classifier
    client.app.dependency_overrides[get_embedder] = lambda: FakeEmbedder()
    try:
        body = {"question": "Can I work from home in the warehouse?", "wrong_answer": "The handbook does not cover this.",
                "correction": "No, warehouse staff are not eligible.", "reported_by": "vijendra",
                "project_id": "learning-api"}
        first = client.post("/errors", json=body)
        assert first.status_code == 201 and first.json()["status"] == "created"
        second = client.post("/errors", json={**body, "question": "Can transport staff work remotely?"})
        assert second.json() == {"status": "merged", "ref": first.json()["ref"]}
        listed = client.get("/errors", params={"project_id": "learning-api"}).json()
        assert listed[0]["recurrence_count"] == 2
    finally:
        client.app.dependency_overrides.clear()


# ---------- task-level deduplication ----------

def test_same_task_recurrence_keeps_human_category_and_skips_llm(session):
    project = "learning-task-dedup"
    capture(session, mistakes_from_results(_results(ROWS), "run-1"), fake_classifier, FakeEmbedder(),
            project_id=project)
    errors = {e.content["error_category"]: e for e in review.list_errors(session, "captured", project)}
    # A human re-classifies the over-refusal error and validates it.
    refusal = errors["over_refusal"]
    review.edit(session, refusal.ref, "vijendra", category="question_ambiguity", lesson_class="knowledge_gap")
    review.validate(session, refusal.ref, "vijendra")

    calls = []

    def counting_classifier(m):
        calls.append(m.occurrence)
        return fake_classifier(m)

    later = capture(session, mistakes_from_results(_results(ROWS), "run-2"), counting_classifier, FakeEmbedder(),
                    project_id=project)
    assert later.created == []                       # no duplicates, even though the LLM would disagree
    assert calls == []                               # every task was already known: no LLM calls at all
    session.refresh(refusal)
    assert refusal.content["error_category"] == "question_ambiguity"  # the human decision stands
    assert refusal.content["recurrence_count"] == 4  # T23 + T27, in two runs
    assert review.seen_in(refusal.content["occurrences"]) == "T23 x2, T27 x2"


def test_archived_errors_do_not_capture_recurrences(session):
    project = "learning-task-archived"
    capture(session, mistakes_from_results(_results(ROWS), "run-1"), fake_classifier, FakeEmbedder(),
            project_id=project)
    date_err = next(e for e in review.list_errors(session, "captured", project)
                    if e.content["error_category"] == "date_arithmetic")
    review.reject(session, date_err.ref, "vijendra", "duplicate")
    later = capture(session, mistakes_from_results(_results(ROWS), "run-2"), fake_classifier, FakeEmbedder(),
                    project_id=project)
    assert len(later.created) == 1                   # T33 starts a fresh error; the archived one stays closed


def test_user_reports_are_not_matched_by_task():
    from app.learning.capture import task_id_of
    assert task_id_of("20261204-141433_learning-b1500-k8:T29") == "T29"
    assert task_id_of("report:1b2c3d") is None
