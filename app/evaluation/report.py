"""Turns raw evaluation results into summary metrics and a readable markdown report."""

import random
import statistics
from collections import defaultdict

from app.evaluation.dataset import TRAP_TYPES
from app.evaluation.scoring import is_refusal


def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round(p / 100 * (len(ordered) - 1)))
    return round(ordered[index], 2)


ARITHMETIC_PATTERNS = {"threshold_boundary", "numeric_comparison", "vat_conversion", "missing_calculation"}


def is_arithmetic(row: dict) -> bool:
    return row.get("trap_type") == "vat_units" or row.get("task_pattern") in ARITHMETIC_PATTERNS


def summarise(results: list[dict]) -> dict:
    """results: one dict per (task, run) with label, tokens, cost, latency, trap info."""
    n = len(results)
    correct = sum(r["label"] == "correct" for r in results)
    partial = sum(r["label"] == "partial" for r in results)

    by_trap = defaultdict(lambda: {"n": 0, "correct": 0, "partial": 0, "trap_mentioned": 0})
    for r in results:
        bucket = by_trap[r["trap_type"]]
        bucket["n"] += 1
        bucket["correct"] += r["label"] == "correct"
        bucket["partial"] += r["label"] == "partial"
        bucket["trap_mentioned"] += r["trap_mentioned"]

    unanswerable = [r for r in results if r["trap_type"] == "unanswerable"]
    hallucinated = sum(r["label"] != "correct" for r in unanswerable)
    # Over-refusal: claimed "not covered" on a question the handbook DOES answer.
    answerable = [r for r in results if r["trap_type"] != "unanswerable"]
    over_refused = [r for r in answerable if r.get("refused", is_refusal(r.get("answer", "")))]

    agent_cost = sum(r["agent_cost_usd"] for r in results)
    judge_cost = sum(r["judge_cost_usd"] for r in results)

    # Stability: did every run of the same task get the same label?
    labels_per_task = defaultdict(set)
    for r in results:
        labels_per_task[r["task_id"]].add(r["label"])
    unstable = sorted(t for t, labels in labels_per_task.items() if len(labels) > 1)

    with_retrieval = [r for r in results if r.get("primary_source_hit") is not None]
    context_tokens = [r["context_tokens"] for r in results if r.get("context_tokens") is not None]

    known = [r for r in results if r.get("known_pattern")]
    with_lessons = [r for r in results if r.get("lesson_refs") is not None]
    known_with_lessons = [r for r in with_lessons if r.get("known_pattern")]

    with_tools = [r for r in results if r.get("tool_calls") is not None]
    arithmetic = [r for r in with_tools if is_arithmetic(r)]

    return {
        "answers": n,
        "tool_use_on_arithmetic_pct": _pct(sum(bool(r["tool_calls"]) for r in arithmetic), len(arithmetic))
        if arithmetic else None,
        "avg_tool_calls": round(statistics.mean(len(r["tool_calls"]) for r in with_tools), 2) if with_tools else None,
        "tool_errors": sum(1 for r in with_tools for c in r["tool_calls"] if "error" in (c.get("output") or {}))
        if with_tools else None,
        "arithmetic_accuracy_pct": _pct(sum(r["label"] == "correct" for r in results if is_arithmetic(r)),
                                        sum(1 for r in results if is_arithmetic(r)))
        if any(is_arithmetic(r) for r in results) else None,
        "repeated_error_rate_pct": _pct(sum(r["label"] != "correct" for r in known), len(known)) if known else None,
        "known_pattern_answers": len(known),
        "avg_lessons_injected": round(statistics.mean(len(r["lesson_refs"]) for r in with_lessons), 2)
        if with_lessons else None,
        "lesson_hit_rate_pct": _pct(sum(r.get("lesson_hit", False) for r in known_with_lessons),
                                    len(known_with_lessons)) if known_with_lessons else None,
        "lessons_on_unrelated_questions": sum(bool(r["lesson_refs"]) for r in with_lessons
                                              if not r.get("known_pattern")) if with_lessons else None,
        "primary_source_hit_pct": _pct(sum(r["primary_source_hit"] for r in with_retrieval),
                                       len(with_retrieval)) if with_retrieval else None,
        "source_recall_pct": round(100 * statistics.mean(r["source_recall"] for r in with_retrieval), 1)
        if with_retrieval else None,
        "avg_context_tokens": round(statistics.mean(context_tokens)) if context_tokens else None,
        "missed_primary_tasks": sorted({r["task_id"] for r in with_retrieval if not r["primary_source_hit"]}),
        "accuracy_pct": _pct(correct, n),
        "partial_pct": _pct(partial, n),
        "incorrect_pct": _pct(n - correct - partial, n),
        "hallucination_rate_pct": _pct(hallucinated, len(unanswerable)) if unanswerable else None,
        "over_refusal_rate_pct": _pct(len(over_refused), len(answerable)) if answerable else None,
        "over_refused_tasks": sorted({r["task_id"] for r in over_refused}),
        "avg_input_tokens": round(statistics.mean(r["input_tokens"] for r in results)) if n else 0,
        "avg_output_tokens": round(statistics.mean(r["output_tokens"] for r in results)) if n else 0,
        "avg_agent_cost_usd": round(agent_cost / n, 6) if n else 0,
        "agent_cost_per_correct_usd": round(agent_cost / correct, 6) if correct else None,
        "total_agent_cost_usd": round(agent_cost, 4),
        "total_judge_cost_usd": round(judge_cost, 4),
        "latency_p50_s": _percentile([r["latency_s"] for r in results], 50),
        "latency_p95_s": _percentile([r["latency_s"] for r in results], 95),
        "unstable_tasks": unstable,
        "by_trap_type": {
            trap: {
                "answers": b["n"],
                "accuracy_pct": _pct(b["correct"], b["n"]),
                "partial_pct": _pct(b["partial"], b["n"]),
                "trap_answer_mentioned": b["trap_mentioned"],
            }
            for trap in TRAP_TYPES if (b := by_trap.get(trap))
        },
    }


def to_markdown(meta: dict, summary: dict, results: list[dict], spot_check: int = 10, seed: int = 7) -> str:
    s = summary
    lines = [
        f"# Baseline report: {meta['label']}",
        "",
        f"- Run at: {meta['started_at']}",
        f"- Agent: `{meta['agent_model']}` (temperature {meta['temperature']}), "
        + ("naive: whole handbook in every prompt" if meta.get("agent", "naive") == "naive"
           else f"{meta.get('agent')}: hybrid retrieval, context budget {meta.get('budget')} tokens, "
             f"top {meta.get('top_k')} sections"
             + (", + lessons from error memory" if meta.get("agent") in ("learning", "tools") else "")
             + (f", + arithmetic tools {meta.get('tools_version') or 'v1'}" if meta.get("agent") == "tools" else "")),
        f"- Judge: `{meta['judge_model']}`, grading rules {meta.get('judge_version', 'v1')}"
        + (f" (re-scored from `{meta['rescored_from']}`)" if meta.get("rescored_from") else ""),
        f"- Tasks: {meta['tasks']} x {meta['runs']} runs = {s['answers']} answers",
        f"- Task set: **{meta.get('golden_set_name', 'golden')}** v{meta['golden_set_version']}, "
        f"fingerprint `{meta['golden_set_sha256'][:16]}`",
        f"- Corpus: {meta['corpus_docs']} documents, fingerprint `{meta['corpus_sha256'][:16]}`",
        "",
        "## Headline numbers",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Accuracy (correct) | **{s['accuracy_pct']}%** |",
        f"| Partial | {s['partial_pct']}% |",
        f"| Incorrect | {s['incorrect_pct']}% |",
        "| Hallucination rate (unanswerable questions) | "
        + (f"{s['hallucination_rate_pct']}%" if s['hallucination_rate_pct'] is not None else "n/a") + " |",
        "| Over-refusal (said 'not covered' when it is) | "
        + (f"{s['over_refusal_rate_pct']}%" if s['over_refusal_rate_pct'] is not None else "n/a")
        + (f" ({', '.join(s['over_refused_tasks'])})" if s['over_refused_tasks'] else "") + " |",
        f"| Avg input tokens per task | {s['avg_input_tokens']:,} |",
        f"| Avg output tokens per task | {s['avg_output_tokens']:,} |",
    ]
    if s.get("primary_source_hit_pct") is not None:
        lines += [
            f"| Retrieval: primary source found | {s['primary_source_hit_pct']}%"
            + (f" (missed: {', '.join(s['missed_primary_tasks'])})" if s['missed_primary_tasks'] else "") + " |",
            f"| Retrieval: all sources recall | {s['source_recall_pct']}% |",
            f"| Avg context tokens (handbook part of prompt) | {s['avg_context_tokens']:,} |",
        ]
    if s.get("repeated_error_rate_pct") is not None:
        lines.append(f"| Repeated error rate (questions with a known mistake pattern) | "
                     f"{s['repeated_error_rate_pct']}% of {s['known_pattern_answers']} answers |")
    if s.get("avg_lessons_injected") is not None:
        lines += [
            f"| Lessons injected per question (avg) | {s['avg_lessons_injected']} |",
            f"| Lesson hit rate (right lesson for a known pattern) | "
            + (f"{s['lesson_hit_rate_pct']}%" if s['lesson_hit_rate_pct'] is not None else "n/a") + " |",
            f"| Answers given a lesson with no known pattern | {s['lessons_on_unrelated_questions']} |",
        ]
    if s.get("tool_use_on_arithmetic_pct") is not None:
        lines += [
            f"| Tool use on arithmetic questions | {s['tool_use_on_arithmetic_pct']}% |",
            f"| Tool calls per answer (avg) | {s['avg_tool_calls']} |",
            f"| Tool calls that returned an error | {s['tool_errors']} |",
        ]
    if s.get("arithmetic_accuracy_pct") is not None:
        lines.append(f"| Accuracy on arithmetic questions | {s['arithmetic_accuracy_pct']}% |")
    lines += [
        f"| Avg agent cost per task | ${s['avg_agent_cost_usd']:.6f} |",
        f"| Agent cost per correct answer | "
        + (f"${s['agent_cost_per_correct_usd']:.6f}" if s['agent_cost_per_correct_usd'] else "n/a") + " |",
        f"| Latency p50 / p95 | {s['latency_p50_s']}s / {s['latency_p95_s']}s |",
        f"| Total cost (agent + judge) | ${s['total_agent_cost_usd'] + s['total_judge_cost_usd']:.4f} |",
        "",
        "## Accuracy by trap type",
        "",
        "| Trap type | Answers | Correct | Partial | Trap answer mentioned |",
        "|---|---|---|---|---|",
    ]
    for trap, b in s["by_trap_type"].items():
        lines.append(f"| {trap} | {b['answers']} | {b['accuracy_pct']}% | {b['partial_pct']}% | {b['trap_answer_mentioned']} |")

    failures = [r for r in results if r["label"] != "correct"]
    lines += ["", f"## Not fully correct ({len(failures)} answers)", ""]
    if failures:
        lines += ["| Task | Run | Trap | Label | Judge reason |", "|---|---|---|---|---|"]
        for r in sorted(failures, key=lambda x: (x["task_id"], x["run"])):
            reason = r["judge_reason"].replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['task_id']} | {r['run']} | {r['trap_type']} | {r['label']} | {reason} |")
    else:
        lines.append("None.")

    if s["unstable_tasks"]:
        lines += ["", "## Unstable tasks (different labels across runs)", "", ", ".join(s["unstable_tasks"])]

    sample = random.Random(seed).sample(results, min(spot_check, len(results)))
    lines += ["", "## Manual spot-check", "",
              "Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.", ""]
    for r in sample:
        lines += [
            f"### {r['task_id']} (run {r['run']}): {r['label']}",
            f"**Q:** {r['question']}",
            "",
            f"**Expected:** {r['expected_answer']}",
            "",
            f"**Answer:** {r['answer']}",
            "",
            f"**Judge:** {r['judge_verdict']} ({r['judge_reason']})",
            "",
            "- [ ] I agree with this grade",
            "",
        ]
    return "\n".join(lines)
