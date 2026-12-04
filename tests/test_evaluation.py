"""Step 0 tests: golden set integrity, scoring logic, and a full offline run.

No real OpenAI calls: a fake client stands in for the API.
"""

import json
from types import SimpleNamespace

from app.evaluation import run_baseline, scoring
from app.evaluation.dataset import (
    CORPUS_DIR,
    TRAP_TYPES,
    Task,
    load_corpus,
    load_golden_set,
)
from app.evaluation.naive_agent import NOT_COVERED, build_system_prompt
from app.evaluation.report import summarise


# ---------- golden set integrity ----------

def test_golden_set_is_well_formed():
    tasks, sha, version = load_golden_set()
    assert len(tasks) >= 40
    assert len({t.id for t in tasks}) == len(tasks), "task ids must be unique"
    assert len(sha) == 64 and version >= 1
    for t in tasks:
        assert t.trap_type in TRAP_TYPES, t.id
        assert t.must_include, f"{t.id} needs at least one must_include fact"
        for doc in t.source_docs:
            assert (CORPUS_DIR / doc).exists(), f"{t.id} cites missing doc {doc}"


def test_every_trap_type_is_covered():
    tasks, _, _ = load_golden_set()
    assert {t.trap_type for t in tasks} == set(TRAP_TYPES)


def test_corpus_loads_and_prompt_contains_every_document():
    docs = load_corpus()
    assert len(docs) >= 20
    prompt = build_system_prompt(docs)
    assert all(f"### Document: {d.name}" in prompt for d in docs)
    assert NOT_COVERED in prompt


# ---------- rule check ----------

TASK = Task(id="X", question="Meal limit?", expected_answer="£75 per day",
            must_include=["£75", ["per day", "a day"]], trap_answer="£50")


def test_rule_check_passes_when_all_facts_present():
    r = scoring.rule_check(TASK, "The limit is £75 a day including VAT.")
    assert r.passed and not r.trap_mentioned


def test_rule_check_reports_missing_fact_and_trap():
    r = scoring.rule_check(TASK, "You can claim £50 per day.")
    assert not r.passed
    assert r.missing == [["£75"]]
    assert r.trap_mentioned


def test_rule_check_is_case_and_whitespace_insensitive():
    r = scoring.rule_check(TASK, "LIMIT:  £75   PER   DAY")
    assert r.passed


# ---------- final label ----------

def _judged(verdict):
    return scoring.JudgeResult(verdict=verdict, reason="")


def test_final_label_needs_both_checks_for_correct():
    ok = scoring.RuleResult(passed=True, missing=[], trap_mentioned=False)
    bad = scoring.RuleResult(passed=False, missing=[["£75"]], trap_mentioned=True)
    assert scoring.final_label(ok, _judged("correct")) == "correct"
    assert scoring.final_label(bad, _judged("correct")) == "partial"
    assert scoring.final_label(ok, _judged("incorrect")) == "partial"
    assert scoring.final_label(bad, _judged("incorrect")) == "incorrect"


# ---------- fake OpenAI client ----------

class FakeClient:
    """Answers with the expected answer for agent calls, and 'correct' for judge calls."""

    def __init__(self, tasks):
        self.answers = {t.question: t.expected_answer for t in tasks}
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, temperature=0, response_format=None, **kwargs):
        if response_format:  # judge call
            content = json.dumps({"verdict": "correct", "reason": "matches"})
            usage = SimpleNamespace(prompt_tokens=300, completion_tokens=20)
        else:  # agent call
            content = self.answers[messages[-1]["content"]]
            usage = SimpleNamespace(prompt_tokens=4000, completion_tokens=40)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))], usage=usage)


def test_judge_parses_json_verdict():
    tasks, _, _ = load_golden_set()
    result = scoring.judge(FakeClient(tasks), tasks[0], "25 days")
    assert result.verdict == "correct" and result.input_tokens == 300


def test_full_offline_run_writes_report(tmp_path, monkeypatch):
    monkeypatch.setattr(run_baseline, "RESULTS_DIR", tmp_path)
    tasks, _, _ = load_golden_set()
    out = run_baseline.main(["--runs", "2", "--workers", "2"], client=FakeClient(tasks))

    s = out["summary"]
    assert s["answers"] == len(tasks) * 2
    assert s["accuracy_pct"] == 100.0  # perfect fake answers must score perfectly
    assert s["avg_input_tokens"] == 4000
    assert set(s["by_trap_type"]) == set(TRAP_TYPES)
    assert (out["out_dir"] / "report.md").read_text(encoding="utf-8").startswith("# Baseline report")
    saved = json.loads((out["out_dir"] / "results.json").read_text(encoding="utf-8"))
    assert saved["meta"]["golden_set_sha256"] == out["meta"]["golden_set_sha256"]


def test_summary_counts_hallucinations():
    rows = [
        {"task_id": "U1", "run": 1, "trap_type": "unanswerable", "label": "incorrect", "trap_mentioned": False,
         "input_tokens": 10, "output_tokens": 1, "latency_s": 1, "agent_cost_usd": 0, "judge_cost_usd": 0},
        {"task_id": "U2", "run": 1, "trap_type": "unanswerable", "label": "correct", "trap_mentioned": False,
         "input_tokens": 10, "output_tokens": 1, "latency_s": 1, "agent_cost_usd": 0, "judge_cost_usd": 0},
    ]
    assert summarise(rows)["hallucination_rate_pct"] == 50.0


# ---------- judge v2, over-refusal, re-scoring ----------

def test_judge_prompt_lists_essential_facts():
    task = Task(id="E", question="q", expected_answer="a", must_include=["£75", ["per day", "a day"]])
    assert scoring.essentials_text(task) == '"£75"; "per day" or "a day"'


def test_refusal_detection():
    assert scoring.is_refusal("The handbook does not cover this.")
    assert scoring.is_refusal("Sorry, that's not covered.")
    assert not scoring.is_refusal("You must cover the costs yourself.")


def test_over_refusal_only_counts_answerable_questions():
    base = {"run": 1, "input_tokens": 1, "output_tokens": 1, "latency_s": 1,
            "agent_cost_usd": 0, "judge_cost_usd": 0, "trap_mentioned": False}
    rows = [
        {**base, "task_id": "A1", "trap_type": "none", "label": "incorrect",
         "answer": "The handbook does not cover this."},
        {**base, "task_id": "A2", "trap_type": "none", "label": "correct", "answer": "25 days."},
        {**base, "task_id": "U1", "trap_type": "unanswerable", "label": "correct",
         "answer": "The handbook does not cover this."},
    ]
    s = summarise(rows)
    assert s["over_refusal_rate_pct"] == 50.0
    assert s["over_refused_tasks"] == ["A1"]


def test_rescore_regrades_saved_answers(tmp_path, monkeypatch):
    from app.evaluation import rescore

    monkeypatch.setattr(run_baseline, "RESULTS_DIR", tmp_path)
    tasks, _, _ = load_golden_set()
    original = run_baseline.main(["--runs", "1", "--limit", "4"], client=FakeClient(tasks))

    # Pretend the old judge was harsher: mark every saved answer partial.
    path = original["out_dir"] / "results.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for r in data["results"]:
        r["label"] = "partial"
    path.write_text(json.dumps(data), encoding="utf-8")

    out = rescore.main([str(original["out_dir"])], client=FakeClient(tasks))
    assert len(out["changed"]) == 4
    assert out["summary"]["accuracy_pct"] == 100.0
    assert out["meta"]["judge_version"] == scoring.JUDGE_VERSION
    assert out["out_dir"].name.endswith(f"_rescored-{scoring.JUDGE_VERSION}")
    assert "Labels changed by re-scoring" in (out["out_dir"] / "report.md").read_text(encoding="utf-8")


def test_rescore_refuses_if_golden_set_changed(tmp_path, monkeypatch):
    import pytest

    from app.evaluation import rescore

    monkeypatch.setattr(run_baseline, "RESULTS_DIR", tmp_path)
    tasks, _, _ = load_golden_set()
    original = run_baseline.main(["--runs", "1", "--limit", "2"], client=FakeClient(tasks))
    path = original["out_dir"] / "results.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["meta"]["golden_set_sha256"] = "0" * 64
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit):
        rescore.main([str(original["out_dir"])], client=FakeClient(tasks))
