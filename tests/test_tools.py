"""Calculator tools: exact arithmetic, safety, the tool-calling loop, metrics and resolution."""

import json
from types import SimpleNamespace

import pytest

from app.db import SessionLocal
from app.evaluation import run_baseline
from app.evaluation.dataset import load_golden_set, resolve_task_set
from app.evaluation.rag_agent import MAX_TOOL_ROUNDS, RagAgent
from app.evaluation.tools import ToolError, calculate, compare, run_tool, vat_convert
from app.learning import review
from app.learning.capture import capture, mistakes_from_results
from tests.fakes import FakeEmbedder, fake_classifier
from tests.test_evaluation import FakeClient
from tests.test_learning import ROWS, _results


# ---------- the tools ----------

def test_vat_convert_both_directions():
    assert vat_convert(3000, "to_excluding")["result"] == 2500.0
    assert vat_convert(540, "to_excluding")["result"] == 450.0
    assert vat_convert(200, "to_including")["result"] == 240.0
    assert vat_convert(100, "to_excluding")["result"] == 83.33  # rounded to pennies
    assert "including VAT is 2500" in vat_convert("£3,000", "to_excluding")["statement"]
    with pytest.raises(ToolError):
        vat_convert(100, "sideways")
    with pytest.raises(ToolError):
        vat_convert(-5, "to_excluding")


def test_compare_is_exact_including_equality():
    assert compare(2100, 2500)["relation"] == "less than"
    assert compare(450, 500)["statement"] == "450 is less than 500"
    assert compare("£25,000", 25000)["relation"] == "equal to"
    assert compare(500.01, 500)["relation"] == "greater than"
    with pytest.raises(ToolError):
        compare(True, 1)


def test_calculate_handles_percentages_and_brackets():
    assert calculate("15% * 1200")["result"] == 180.0
    assert calculate("(120000 - 8000) - 4000")["result"] == 108000.0
    assert calculate("25 * 3 / 5")["result"] == 15.0
    assert calculate("17 % 5")["result"] == 2.0  # bare % between numbers is modulo


@pytest.mark.parametrize("attack", [
    "__import__('os').system('dir')",
    "open('secrets.txt').read()",
    "(1).__class__",
    "'a' * 10",
    "2 ** 10000000",
    "x + 1",
    "1" * 300,
])
def test_calculate_refuses_anything_but_arithmetic(attack):
    with pytest.raises(ToolError):
        calculate(attack)


@pytest.mark.parametrize("date_expression", [
    "Friday + 1 working day", "3 working days from Tuesday", "15:30 + 1 day", "2025-01-01 + 1 day",
])
def test_calculate_refuses_dates_with_a_helpful_message(date_expression):
    out = run_tool("calculate", {"expression": date_expression})
    assert "not supported" in out["error"] and "count days" in out["error"]


def test_tool_instruction_is_scoped_to_numbers():
    from app.evaluation.rag_agent import TOOLS_INSTRUCTION
    assert "cannot handle days, dates or times" in TOOLS_INSTRUCTION
    assert "ANY arithmetic" not in TOOLS_INSTRUCTION


def test_run_tool_returns_errors_instead_of_raising():
    assert run_tool("calculate", json.dumps({"expression": "1/0"})) == {"error": "division by zero"}
    assert "unknown tool" in run_tool("delete_files", "{}")["error"]
    assert "error" in run_tool("compare", "not json")
    assert "error" in run_tool("compare", json.dumps({"a": 1}))  # missing argument
    assert run_tool("compare", {"a": 1, "b": 2})["relation"] == "less than"


# ---------- the tool-calling loop ----------

def _msg(content=None, tool_calls=None):
    return SimpleNamespace(content=content, tool_calls=tool_calls)


def _resp(message, prompt=100, completion=10):
    return SimpleNamespace(choices=[SimpleNamespace(message=message)],
                           usage=SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion))


def _call(i, name, args):
    return SimpleNamespace(id=f"call_{i}", function=SimpleNamespace(name=name, arguments=json.dumps(args)))


class ScriptedToolClient:
    """First asks for VAT conversion and a comparison, then answers using the tool results."""

    def __init__(self):
        self.requests = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, temperature=0, tools=None, tool_choice=None, **kw):
        self.requests.append({"messages": list(messages), "tools": tools, "tool_choice": tool_choice})
        tool_results = [m for m in messages if m["role"] == "tool"]
        if not tool_results:
            return _resp(_msg(tool_calls=[_call(1, "vat_convert", {"amount": 2520, "direction": "to_excluding"}),
                                          _call(2, "compare", {"a": 2100, "b": 2500})]))
        statement = json.loads(tool_results[-1]["content"])["statement"]
        return _resp(_msg(content=f"The line manager. {statement}."))


class AlwaysToolsClient:
    """Keeps calling tools until it is not allowed to."""

    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, temperature=0, tools=None, tool_choice=None, **kw):
        if tool_choice == "none":
            return _resp(_msg(content="Final answer."))
        return _resp(_msg(tool_calls=[_call(len(messages), "calculate", {"expression": "1+1"})]))


def _agent(client, handbook, **kw):
    return RagAgent(client, handbook, SessionLocal, use_tools=True, save_snapshots=False, **kw)


def test_tool_loop_runs_tools_and_records_every_call(handbook):
    client = ScriptedToolClient()
    got = _agent(client, handbook).answer("Office chairs cost £2,520 including VAT. Who approves?")

    assert got.answer == "The line manager. 2100 is less than 2500."
    assert [c["tool"] for c in got.tool_calls] == ["vat_convert", "compare"]
    assert got.tool_calls[0]["output"]["result"] == 2100.0
    assert got.input_tokens == 200 and got.output_tokens == 20     # summed over both rounds
    first = client.requests[0]
    assert first["tools"] and first["tool_choice"] == "auto"
    assert "exact arithmetic tools" in first["messages"][0]["content"]
    second = client.requests[1]["messages"]
    assert second[2]["role"] == "assistant" and len(second[2]["tool_calls"]) == 2
    assert [m["tool_call_id"] for m in second if m["role"] == "tool"] == ["call_1", "call_2"]


def test_tool_loop_stops_after_max_rounds(handbook):
    got = _agent(AlwaysToolsClient(), handbook).answer("What is 1+1?")
    assert got.answer == "Final answer."
    assert len(got.tool_calls) == MAX_TOOL_ROUNDS


def test_without_tools_no_tool_definitions_are_sent(handbook):
    client = ScriptedToolClient()
    got = RagAgent(client, handbook, SessionLocal, use_tools=False, save_snapshots=False).answer("Any question?")
    assert client.requests[0]["tools"] is None       # no tool definitions offered
    assert "exact arithmetic tools" not in client.requests[0]["messages"][0]["content"]
    assert got.tool_calls is None


# ---------- evaluation and resolution ----------

def test_tools_agent_offline_run_reports_tool_metrics(handbook, tmp_path, monkeypatch):
    monkeypatch.setattr(run_baseline, "RESULTS_DIR", tmp_path)
    tasks = load_golden_set(resolve_task_set("holdout")[1])[0]
    out = run_baseline.main(["--agent", "tools", "--set", "holdout", "--runs", "1"],
                            client=FakeClient(tasks), embedder=FakeEmbedder())
    s = out["summary"]
    assert out["meta"]["agent"] == "tools"
    assert s["tool_use_on_arithmetic_pct"] == 0.0   # the fake model never calls tools
    assert s["arithmetic_accuracy_pct"] is not None
    report = (out["out_dir"] / "report.md").read_text(encoding="utf-8")
    assert "Tool use on arithmetic questions" in report and "+ arithmetic tools v2" in report
    assert out["meta"]["tools_version"] == "v2" and "toolsv2" in out["out_dir"].name


def test_error_can_be_marked_mitigated_with_evidence():
    with SessionLocal() as session:
        capture(session, mistakes_from_results(_results(ROWS), "run-t"), fake_classifier, FakeEmbedder(),
                project_id="tools-resolution")
        err = review.list_errors(session, "captured", "tools-resolution")[0]
        updated = review.edit(session, err.ref, "vijendra", resolution="mitigated",
                              note="Fixed by calculator tools: see comparison report")
        assert updated.content["resolution_status"] == "mitigated"
        assert "[mitigated] Fixed by calculator tools" in updated.content["corrective_action"]
        with pytest.raises(review.ReviewError):
            review.edit(session, err.ref, "vijendra", resolution="gone")
