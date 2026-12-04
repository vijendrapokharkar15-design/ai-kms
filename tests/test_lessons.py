"""Stage 3b tests: lessons, approval, the pre-flight check, the learning agent, metrics and compare."""

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.evaluation import compare as compare_mod
from app.evaluation import run_baseline
from app.evaluation.dataset import load_golden_set, resolve_task_set
from app.governance import service
from app.governance.enums import LifecycleStatus
from app.governance.models import Record
from app.governance.schemas import RecordUpdate, TransitionRequest
from app.learning import lessons, preflight, review
from app.learning.capture import capture, mistakes_from_results
from app.retrieval.search import hybrid_search
from tests.fakes import FakeEmbedder, fake_classifier
from tests.test_evaluation import FakeClient
from tests.test_learning import ROWS, _results

GOLDEN = {t.id: t.question for t in load_golden_set()[0]}
HOLDOUT_TASKS = load_golden_set(resolve_task_set("holdout")[1])[0]


def _golden_rows():
    """ROWS from test_learning, but with the real golden questions so lessons get real examples."""
    return [{**r, "question": GOLDEN.get(r["task_id"], r["question"])} for r in ROWS]


def _error_memory(session, project, run="run-L", validate=True):
    capture(session, mistakes_from_results(_results(_golden_rows()), run), fake_classifier, FakeEmbedder(),
            project_id=project)
    errors = review.list_errors(session, "captured", project)
    if validate:
        for e in errors:
            review.validate(session, e.ref, "vijendra")
    return errors


@pytest.fixture()
def session():
    with SessionLocal() as s:
        yield s


# ---------- drafting and approval ----------

def test_lessons_are_drafted_only_from_validated_lesson_worthy_errors(session):
    project = "lessons-draft"
    errors = _error_memory(session, project)
    # make one error a knowledge gap: it must not become a lesson
    gap = next(e for e in errors if e.content["error_category"] == "date_arithmetic")
    review.edit(session, gap.ref, "vijendra", lesson_class="knowledge_gap")

    result = lessons.draft_lessons(session, FakeEmbedder(), project_id=project)
    assert len(result.drafted) == 2 and gap.ref in result.skipped

    drafted = lessons.list_lessons(session, "validated", project)
    boundary = next(l for l in drafted if l.content["error_category"] == "threshold_boundary")
    assert boundary.content["lesson"] == "prevent threshold_boundary"  # the human-validated text, verbatim
    assert boundary.content["evidence_count"] == 2
    assert GOLDEN["T28"] in boundary.content["example_questions"]
    assert boundary.lifecycle_status == "validated"  # waiting for approval

    again = lessons.draft_lessons(session, FakeEmbedder(), project_id=project)
    assert again.drafted == []


def test_unvalidated_errors_do_not_become_lessons(session):
    project = "lessons-unvalidated"
    _error_memory(session, project, validate=False)
    assert lessons.draft_lessons(session, FakeEmbedder(), project_id=project).drafted == []


def test_lesson_activation_and_edits_need_approval(session):
    project = "lessons-approval"
    _error_memory(session, project)
    lessons.draft_lessons(session, FakeEmbedder(), project_id=project)
    lesson = lessons.list_lessons(session, "validated", project)[0]

    with pytest.raises(service.ApprovalRequired):
        service.transition_record(session, lesson.record_id, TransitionRequest(
            target_status=LifecycleStatus.ACTIVE, actor="someone", reason="sneaky"))
    approved = lessons.approve(session, lesson.ref, "vijendra")
    assert approved.lifecycle_status == "active" and approved.validation_status == "human_approved"

    edit = RecordUpdate(actor="agent", reason="tweak", summary="changed")
    with pytest.raises(service.ApprovalRequired):
        service.update_record(session, lesson.record_id, edit)


# ---------- pre-flight ----------

def _active_lessons(session, project):
    _error_memory(session, project)
    lessons.draft_lessons(session, FakeEmbedder(), project_id=project)
    for l in lessons.list_lessons(session, "validated", project):
        lessons.approve(session, l.ref, "vijendra")
    return {l.content["error_category"]: l for l in lessons.list_lessons(session, "active", project)}


def test_preflight_finds_relevant_lessons_and_skips_unrelated(session):
    project = "lessons-preflight"
    active = _active_lessons(session, project)
    e = FakeEmbedder()

    hits = preflight.relevant_lessons(session, "Who approves a purchase of exactly £25,000 excluding VAT?", e,
                                      project_id=project)
    assert hits and hits[0].category == "threshold_boundary"

    hits = preflight.relevant_lessons(session, "Can I work remotely from France for a week?", e, project_id=project)
    assert [h.category for h in hits][:1] == ["over_refusal"]

    assert preflight.relevant_lessons(session, "How long must financial records be kept?", e,
                                      project_id=project) == []

    session.refresh(active["threshold_boundary"])
    assert active["threshold_boundary"].usage_count >= 1


def test_draft_lessons_are_not_used_before_approval(session):
    project = "lessons-not-approved"
    _error_memory(session, project)
    lessons.draft_lessons(session, FakeEmbedder(), project_id=project)
    assert preflight.relevant_lessons(session, "Who approves exactly £25,000 excluding VAT?", FakeEmbedder(),
                                      project_id=project) == []


def test_lessons_never_appear_in_knowledge_search(session):
    project = "lessons-search"
    _active_lessons(session, project)
    hits = hybrid_search(session, "approve purchase limit", FakeEmbedder(), k=20, project_id=project)
    assert hits == []  # this project only holds errors and lessons, no knowledge


# ---------- recurrence despite a lesson ----------

def test_recurring_mistake_sends_its_lesson_for_review(session):
    project = "lessons-recur"
    active = _active_lessons(session, project)
    result = capture(session, mistakes_from_results(_results(_golden_rows()), "run-later"), fake_classifier,
                     FakeEmbedder(), project_id=project)
    assert active["threshold_boundary"].ref in result.lessons_flagged
    session.refresh(active["threshold_boundary"])
    assert active["threshold_boundary"].lifecycle_status == "under_review"
    # a human can approve it again after reviewing
    assert lessons.approve(session, active["threshold_boundary"].ref, "vijendra").lifecycle_status == "active"


# ---------- the learning agent end to end (offline) ----------

def test_learning_agent_offline_run_on_holdout(handbook, tmp_path, monkeypatch):
    with SessionLocal() as s:
        _active_lessons(s, "quillmere")
    monkeypatch.setattr(run_baseline, "RESULTS_DIR", tmp_path)
    out = run_baseline.main(["--agent", "learning", "--set", "holdout", "--runs", "1"],
                            client=FakeClient(HOLDOUT_TASKS), embedder=FakeEmbedder())
    s = out["summary"]
    assert out["meta"]["agent"] == "learning"
    assert s["repeated_error_rate_pct"] == 0.0     # fake answers are always right
    assert s["known_pattern_answers"] > 0
    assert s["lesson_hit_rate_pct"] is not None and s["lesson_hit_rate_pct"] > 50
    by_task = {r["task_id"]: r for r in out["results"]}
    assert by_task["H16"]["lesson_refs"] == []     # control question gets no lesson
    assert by_task["H10"]["lesson_hit"]            # date lesson reaches a new date question

    with SessionLocal() as s:
        snap = s.execute(select(Record).where(Record.ref == by_task["H10"]["snapshot_ref"])).scalar_one()
        assert snap.content["lesson_refs_used"] == by_task["H10"]["lesson_refs"]
    report = (out["out_dir"] / "report.md").read_text(encoding="utf-8")
    assert "Repeated error rate" in report and "Lesson hit rate" in report


# ---------- compare ----------

def _run(labels: dict[str, str], sha="x" * 64):
    rows = []
    for task_id, runs in labels.items():
        for i, ch in enumerate(runs, 1):
            label = {"c": "correct", "p": "partial", "i": "incorrect"}[ch]
            rows.append({"task_id": task_id, "run": i, "trap_type": "none", "label": label, "answer": "a",
                         "trap_mentioned": False, "input_tokens": 100, "output_tokens": 10, "latency_s": 1,
                         "agent_cost_usd": 0, "judge_cost_usd": 0})
    return {"meta": {"golden_set_sha256": sha, "golden_set_name": "holdout"}, "results": rows}


def test_compare_finds_improvements_and_regressions():
    before = _run({"H01": "iii", "H02": "ccc", "H03": "cci", "H04": "iii"})
    after = _run({"H01": "ccc", "H02": "cii", "H03": "ccc", "H04": "iic"})
    c = compare_mod.compare(before, after)
    assert [r[0] for r in c["improved"]] == ["H01"]
    assert [r[0] for r in c["regressed"]] == ["H02"]
    assert c["before"]["accuracy_pct"] < c["after"]["accuracy_pct"]
    md = compare_mod.to_markdown(c, "before", "after")
    assert "## Improved (1 tasks)" in md and "## Regressed (1 tasks)" in md


def test_compare_refuses_different_task_sets():
    with pytest.raises(ValueError):
        compare_mod.compare(_run({"H01": "c"}, "a" * 64), _run({"H01": "c"}, "b" * 64))
