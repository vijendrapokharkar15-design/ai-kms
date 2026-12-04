"""Compares two evaluation runs on the same task set: metrics side by side, plus every task that
improved or regressed (by majority label across runs).

Repeated error rates are recomputed for BOTH runs with today's error memory, so an older run
that was recorded before any errors existed can still be compared fairly.

Usage:
    python -m app.evaluation.compare eval/results/<before> eval/results/<after>
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from app.evaluation.report import summarise

ORDER = {"incorrect": 0, "partial": 1, "correct": 2}


def majority(labels: list[str]) -> str:
    counts = Counter(labels)
    best = max(counts.values())
    # ties resolve to the worse label, so improvements are never overstated
    return min((label for label, c in counts.items() if c == best), key=lambda x: ORDER[x])


def per_task(results: list[dict]) -> dict[str, dict]:
    grouped = defaultdict(list)
    for r in results:
        grouped[r["task_id"]].append(r)
    return {t: {"labels": "".join(x["label"][0] for x in sorted(rows, key=lambda x: x["run"])),
                "majority": majority([x["label"] for x in rows]),
                "trap_type": rows[0]["trap_type"],
                "task_pattern": rows[0].get("task_pattern")} for t, rows in grouped.items()}


def compare(before: dict, after: dict, session=None) -> dict:
    if before["meta"]["golden_set_sha256"] != after["meta"]["golden_set_sha256"]:
        raise ValueError("The two runs used different task sets, so they cannot be compared.")

    task_set = after["meta"].get("golden_set_name", "golden")
    if session is not None:
        from app.learning.patterns import annotate
        annotate(before["results"], task_set, session)
        annotate(after["results"], task_set, session)

    sb, sa = summarise(before["results"]), summarise(after["results"])
    tb, ta = per_task(before["results"]), per_task(after["results"])
    improved, regressed = [], []
    for task_id in sorted(ta):
        b, a = tb.get(task_id), ta[task_id]
        if not b:
            continue
        delta = ORDER[a["majority"]] - ORDER[b["majority"]]
        row = (task_id, b["labels"], a["labels"], a["trap_type"], a["task_pattern"])
        if delta > 0:
            improved.append(row)
        elif delta < 0:
            regressed.append(row)
    return {"task_set": task_set, "before": sb, "after": sa, "improved": improved, "regressed": regressed}


METRICS = [
    ("Accuracy", "accuracy_pct", "%"),
    ("Repeated error rate", "repeated_error_rate_pct", "%"),
    ("Over-refusal", "over_refusal_rate_pct", "%"),
    ("Hallucination", "hallucination_rate_pct", "%"),
    ("Avg input tokens", "avg_input_tokens", ""),
    ("Primary source found", "primary_source_hit_pct", "%"),
    ("Lessons per question", "avg_lessons_injected", ""),
    ("Lesson hit rate", "lesson_hit_rate_pct", "%"),
    ("Accuracy on arithmetic questions", "arithmetic_accuracy_pct", "%"),
    ("Tool use on arithmetic questions", "tool_use_on_arithmetic_pct", "%"),
    ("Tool calls per answer", "avg_tool_calls", ""),
]


def to_markdown(c: dict, before_name: str, after_name: str) -> str:
    def fmt(v, unit):
        return "n/a" if v is None else (f"{v:,}{unit}" if isinstance(v, int) else f"{v}{unit}")

    lines = [f"# Comparison on the {c['task_set']} set", "", f"- Before: `{before_name}`", f"- After: `{after_name}`",
             "", "| Metric | Before | After |", "|---|---|---|"]
    for name, key, unit in METRICS:
        lines.append(f"| {name} | {fmt(c['before'].get(key), unit)} | {fmt(c['after'].get(key), unit)} |")
    for title, rows in (("Improved", c["improved"]), ("Regressed", c["regressed"])):
        lines += ["", f"## {title} ({len(rows)} tasks)", ""]
        if rows:
            lines += ["| Task | Before runs | After runs | Trap | Mistake pattern |", "|---|---|---|---|---|"]
            lines += [f"| {t} | {b} | {a} | {trap} | {p or '-'} |" for t, b, a, trap, p in rows]
        else:
            lines.append("None.")
    return "\n".join(lines) + "\n"


def main(argv=None, session=None) -> dict:
    parser = argparse.ArgumentParser(description="Compare two evaluation runs.")
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args(argv)
    before_dir, after_dir = Path(args.before), Path(args.after)
    before = json.loads((before_dir / "results.json").read_text(encoding="utf-8"))
    after = json.loads((after_dir / "results.json").read_text(encoding="utf-8"))

    own_session = session is None
    if own_session:
        from app.db import SessionLocal
        session = SessionLocal()
    try:
        result = compare(before, after, session)
    except ValueError as exc:
        sys.exit(str(exc))
    finally:
        if own_session:
            session.close()

    md = to_markdown(result, before_dir.name, after_dir.name)
    out = after_dir / f"comparison_vs_{before_dir.name}.md"
    out.write_text(md, encoding="utf-8")
    print(md)
    print(f"Saved to {out}")
    return result


if __name__ == "__main__":
    main()
