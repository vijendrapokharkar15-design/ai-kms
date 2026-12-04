"""Demo tests: the data layer and a headless smoke test of every page."""

import json
from pathlib import Path

import pytest

from app.db import SessionLocal
from demo import data
from tests.fakes import FakeEmbedder
from tests.test_evaluation import FakeClient
from tests.test_lessons import _active_lessons

ROOT = Path(__file__).resolve().parents[1]
PAGES = [str(ROOT / p) for p in ("demo/Home.py", "demo/pages/1_Ask.py", "demo/pages/2_Journey.py",
                                 "demo/pages/3_Error_memory.py", "demo/pages/4_Record_explorer.py")]


def _write_run(root, folder, agent, task_set, acc, started, judge="v2", tools_version=None, partial=False,
               task_ids=("T01", "T02")):
    rows = [{"task_id": t, "run": r, "trap_type": "vat_units" if t == "T02" else "none",
             "label": "correct" if r == 1 else "incorrect", "answer": f"{agent} answer {t}",
             "question": f"question {t}", "expected_answer": "x", "judge_reason": "because",
             "input_tokens": 1000 if agent == "naive" else 300, "output_tokens": 20, "latency_s": 1.0,
             "agent_cost_usd": 0.0001, "retrieved_refs": ["KN-000001"] if agent != "naive" else [],
             "retrieved_docs": ["hr-annual-leave.md"] if agent != "naive" else None,
             "lesson_refs": [] if agent in ("learning", "tools") else None,
             "tool_calls": [{"tool": "compare", "arguments": '{"a": 1, "b": 2}',
                             "output": {"statement": "1 is less than 2"}}] if agent == "tools" else None,
             "snapshot_ref": "CTX-000001" if agent != "naive" else None}
            for t in task_ids for r in (1, 2, 3)]
    summary = {"accuracy_pct": acc, "avg_input_tokens": rows[0]["input_tokens"],
               "by_trap_type": {"none": {"accuracy_pct": acc}, "vat_units": {"accuracy_pct": acc - 10}}}
    meta = {"agent": agent, "golden_set_name": task_set, "started_at": started, "judge_version": judge,
            "tools_version": tools_version, "partial_run": partial, "golden_set_sha256": "x" * 64}
    (root / folder).mkdir(parents=True)
    (root / folder / "results.json").write_text(json.dumps({"meta": meta, "summary": summary, "results": rows}))


@pytest.fixture()
def results(tmp_path, monkeypatch):
    _write_run(tmp_path, "a_naive_v1", "naive", "golden", 55.0, "2026-12-04T12:00", judge="v1")
    _write_run(tmp_path, "a_naive_v1_rescored-v2", "naive", "golden", 72.5, "2026-12-04T12:00")
    _write_run(tmp_path, "b_rag", "rag", "golden", 84.2, "2026-12-04T13:00")
    _write_run(tmp_path, "b_rag_holdout", "rag", "holdout", 76.5, "2026-12-04T13:10", task_ids=("H01",))
    _write_run(tmp_path, "c_learning_old", "learning", "golden", 80.0, "2026-12-04T14:00")
    _write_run(tmp_path, "d_learning_new", "learning", "golden", 87.5, "2026-12-04T14:30")
    _write_run(tmp_path, "e_tools_v1", "tools", "golden", 88.3, "2026-12-04T15:10")
    _write_run(tmp_path, "f_tools_v2", "tools", "golden", 90.8, "2026-12-04T15:00", tools_version="v2")
    _write_run(tmp_path, "g_smoke", "tools", "golden", 100.0, "2026-12-04T16:00", tools_version="v2", partial=True)
    monkeypatch.setenv("DEMO_RESULTS_DIR", str(tmp_path))
    return tmp_path


# ---------- journey ----------

def test_journey_picks_the_right_run_per_stage(results):
    picked = {r.agent: r.folder for r in data.journey("golden")}
    assert picked == {"naive": "a_naive_v1_rescored-v2",   # judge v2 only
                      "rag": "b_rag",
                      "learning": "d_learning_new",          # latest
                      "tools": "f_tools_v2"}                 # newest tools version beats a later v1 run; smoke run ignored
    rows = data.journey_table()
    assert [r["stage"] for r in rows] == [name for _, name in data.STAGES]
    assert rows[1]["holdout_accuracy"] == 76.5 and rows[0]["holdout_accuracy"] is None
    assert rows[-1]["golden_vat"] == 80.8


def test_trap_table_and_task_matrix(results):
    traps = data.trap_table("golden")
    assert traps["+ arithmetic tools"]["none"] == 90.8
    matrix = {row["task"]: row for row in data.task_matrix("golden")}
    assert matrix["T01"]["Stage 2: retrieval"] == "cii"


def test_replay_returns_saved_answer_with_runs(results):
    got = data.replay("golden", "T02", "tools", run_no=2)
    assert got["answer"] == "tools answer T02" and got["runs"] == "cii" and got["run"] == 2
    assert got["tool_calls"][0]["tool"] == "compare"
    assert data.replay("holdout", "H01", "naive") is None    # no naive holdout run
    assert data.naive_reference_tokens() == 1000


# ---------- live answers (offline fakes) ----------

def test_live_answer_explains_itself(handbook):
    from app.evaluation.dataset import load_golden_set
    tasks = load_golden_set()[0]
    question = tasks[0].question
    got = data.live_answer(question, "tools", client=FakeClient(tasks), embedder=FakeEmbedder())
    assert got["answer"] == tasks[0].expected_answer
    assert got["retrieved"] and {"ref", "title", "score", "body"} <= set(got["retrieved"][0])
    assert got["snapshot_ref"].startswith("CTX-")
    naive = data.live_answer(question, "naive", client=FakeClient(tasks))
    assert naive["retrieved"] == [] and naive["input_tokens"] == 4000


# ---------- records, errors, lessons ----------

def test_explorer_shows_superseded_rule_with_history_and_relations(handbook):
    ref = data.ref_for_source("it-device-policy.md#lost-devices")
    found = data.explore(ref)
    assert found["record"]["lifecycle_status"] == "superseded"
    assert [v["version"] for v in found["versions"]] == list(range(1, len(found["versions"]) + 1))
    assert any(a["action"] == "supersede" and a["approved_by"] for a in found["audit"])
    assert any(r["relation"] == "supersedes" and r["to"] == ref for r in found["relations"])
    assert data.explore("KN-999999") is None


def test_error_memory_tables_and_story(handbook):
    with SessionLocal() as s:
        active = _active_lessons(s, "demo-test")  # own project: shared lessons would be flagged by other tests
    errors = data.errors_table("demo-test")
    lessons = data.lessons_table("demo-test")
    assert errors and lessons
    assert {"ref", "status", "category", "recurrences", "seen_in"} <= set(errors[0])
    source_error = active["threshold_boundary"].content["source_errors"][0]
    events = data.story(source_error)
    actions = [e["action"] for e in events]
    assert "create" in actions and "transition" in actions
    assert {e["record"] for e in events} >= {source_error, active["threshold_boundary"].ref}
    assert data.conflict_reviews()  # the handbook fixture approved planted conflicts
    assert data.counts()["knowledge"] > 0


# ---------- every page renders ----------

@pytest.mark.parametrize("page", PAGES, ids=lambda p: Path(p).name)
def test_no_bare_expressions_for_streamlit_magic(page):
    """Streamlit 'magic' displays any bare expression, e.g. `a() if x else b()` dumps an internal object."""
    import ast
    tree = ast.parse(Path(page).read_text(encoding="utf-8"))
    bare = [n.lineno for n in ast.walk(tree)
            if isinstance(n, ast.Expr) and not isinstance(n.value, (ast.Call, ast.Constant))]
    assert bare == [], f"bare expressions on lines {bare}"


@pytest.mark.parametrize("page", PAGES, ids=lambda p: Path(p).name)
def test_page_renders_without_errors(page, results, handbook):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(page, default_timeout=60).run()
    assert not at.exception, [e.value for e in at.exception]


def test_record_explorer_quick_button_loads_a_record(results, handbook):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "demo/pages/4_Record_explorer.py"), default_timeout=60).run()
    at.button[0].click().run()
    assert not at.exception
    assert any(m.value == "superseded" for m in at.metric)
