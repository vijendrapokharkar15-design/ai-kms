"""Runs the golden task set through the naive agent and writes a baseline report.

Usage (from the project folder, with .venv active):
    python -m app.evaluation.run_baseline                 # full run: 40 tasks x 3 runs
    python -m app.evaluation.run_baseline --limit 3 --runs 1   # quick smoke test
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from app.config import get_settings
from app.evaluation import scoring
from app.evaluation.dataset import (
    EVAL_DIR,
    RESULTS_DIR,
    resolve_task_set,
    corpus_fingerprint,
    load_corpus,
    load_golden_set,
)
from app.evaluation.naive_agent import NaiveAgent
from app.evaluation.pricing import PRICES_PER_MILLION, cost_usd
from app.evaluation.report import summarise, to_markdown


def score_answer(client, task, answer: str, judge_model: str) -> dict:
    """Rule check + judge for one answer. Shared by the baseline run and the re-score command."""
    rule = scoring.rule_check(task, answer)
    judged = scoring.judge(client, task, answer, model=judge_model)
    return {
        "label": scoring.final_label(rule, judged),
        "rule_passed": rule.passed,
        "rule_missing": rule.missing,
        "trap_mentioned": rule.trap_mentioned,
        "refused": scoring.is_refusal(answer),
        "judge_verdict": judged.verdict,
        "judge_reason": judged.reason,
        "judge_cost_usd": cost_usd(judge_model, judged.input_tokens, judged.output_tokens),
    }


def retrieval_metrics(task, got) -> dict:
    """Did retrieval find the documents that hold the answer? (retrieval agents only)"""
    if got.retrieved_docs is None or not task.source_docs:
        return {}
    found = set(got.retrieved_docs)
    return {
        "primary_source_hit": task.source_docs[0] in found,
        "source_recall": round(sum(d in found for d in task.source_docs) / len(task.source_docs), 3),
    }


def evaluate_one(agent, client, task, run: int, judge_model: str) -> dict:
    got = agent.answer(task.question)
    return {
        "task_id": task.id,
        "run": run,
        "trap_type": task.trap_type,
        "difficulty": task.difficulty,
        "question": task.question,
        "expected_answer": task.expected_answer,
        "answer": got.answer,
        "input_tokens": got.input_tokens,
        "output_tokens": got.output_tokens,
        "latency_s": got.latency_s,
        "agent_cost_usd": cost_usd(agent.model, got.input_tokens, got.output_tokens),
        "retrieved_docs": got.retrieved_docs,
        "retrieved_refs": got.retrieved_refs,
        "context_tokens": got.context_tokens,
        "snapshot_ref": got.snapshot_ref,
        "lesson_refs": got.lesson_refs,
        "lesson_categories": got.lesson_categories,
        "tool_calls": got.tool_calls,
        **retrieval_metrics(task, got),
        **score_answer(client, task, got.answer, judge_model),
    }


def _require_ingested_handbook(session_factory, project_id: str = "quillmere") -> None:
    from sqlalchemy import func, select

    from app.governance.models import Record
    with session_factory() as session:
        n = session.execute(select(func.count()).select_from(Record).where(
            Record.project_id == project_id, Record.lifecycle_status == "active")).scalar_one()
    if n == 0:
        sys.exit("No active handbook records found. Run first:  python -m app.ingestion.ingest eval/corpus")


def _tools_version() -> str:
    from app.evaluation.tools import TOOLS_VERSION
    return TOOLS_VERSION


def _fmt_pct(value) -> str:
    return f"{value}%" if value is not None else "n/a"


def print_headline(summary: dict, out_dir) -> None:
    print()
    print(f"Accuracy: {summary['accuracy_pct']}%  |  "
          f"Hallucination: {_fmt_pct(summary['hallucination_rate_pct'])}  |  "
          f"Over-refusal: {_fmt_pct(summary['over_refusal_rate_pct'])}  |  "
          f"Avg input tokens: {summary['avg_input_tokens']:,}  |  "
          + (f"Primary source found: {summary['primary_source_hit_pct']}%  |  "
             if summary.get("primary_source_hit_pct") is not None else "")
          + (f"Repeated errors: {summary['repeated_error_rate_pct']}%  |  "
             if summary.get("repeated_error_rate_pct") is not None else "")
          + (f"Tool use on arithmetic: {summary['tool_use_on_arithmetic_pct']}%  |  "
             if summary.get("tool_use_on_arithmetic_pct") is not None else "") +
          f"Total cost: ${summary['total_agent_cost_usd'] + summary['total_judge_cost_usd']:.4f}")
    print(f"Report written to {out_dir}")


def main(argv=None, client=None, embedder=None) -> dict:
    parser = argparse.ArgumentParser(description="Run the golden task set through an agent.")
    parser.add_argument("--agent", choices=["naive", "rag", "learning", "tools"], default="naive",
                        help="naive = whole handbook; rag = Stage 2 retrieval; learning = rag + lessons (Stage 3); "
                             "tools = learning + arithmetic tools")
    parser.add_argument("--lesson-threshold", type=float, default=None,
                        help="Minimum similarity for a lesson to be used (learning only, default 0.30)")
    parser.add_argument("--max-lessons", type=int, default=None, help="Lessons per question (learning only, default 3)")
    parser.add_argument("--budget", type=int, default=1500, help="Context token budget (rag only)")
    parser.add_argument("--top-k", type=int, default=8, help="Sections retrieved before packing (rag only)")
    parser.add_argument("--set", dest="task_set", default="golden",
                        help="Task set: golden (default), holdout, or a path to a YAML file")
    parser.add_argument("--runs", type=int, default=3, help="Runs per task (default 3)")
    parser.add_argument("--limit", type=int, default=None, help="Only the first N tasks (for testing)")
    parser.add_argument("--model", default=None, help="Agent model (default from .env)")
    parser.add_argument("--judge-model", default="gpt-4o", help="Judge model (default gpt-4o)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel requests (default 4)")
    parser.add_argument("--label", default=None, help="Name used in the output folder")
    args = parser.parse_args(argv)

    settings = get_settings()
    if client is None:
        if not settings.openai_api_key or settings.openai_api_key.startswith("sk-your"):
            sys.exit("Set OPENAI_API_KEY in .env first.")
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)

    model = args.model or settings.openai_chat_model
    docs = load_corpus()
    set_name, set_path = resolve_task_set(args.task_set)
    tasks, golden_sha, golden_version = load_golden_set(set_path)
    if args.limit:
        tasks = tasks[: args.limit]

    if args.agent in ("rag", "learning", "tools"):
        from app.db import SessionLocal
        from app.evaluation.rag_agent import RagAgent
        if embedder is None:
            from app.retrieval.embeddings import OpenAIEmbedder
            embedder = OpenAIEmbedder(client)
        _require_ingested_handbook(SessionLocal)
        agent = RagAgent(client, embedder, SessionLocal, model=model, budget=args.budget, top_k=args.top_k,
                         use_lessons=args.agent in ("learning", "tools"), lesson_threshold=args.lesson_threshold,
                         max_lessons=args.max_lessons, use_tools=args.agent == "tools")
    else:
        agent = NaiveAgent(client, docs, model=model)
    label = args.label or {"naive": "naive-baseline", "rag": f"rag-b{args.budget}-k{args.top_k}",
                           "learning": f"learning-b{args.budget}-k{args.top_k}",
                           "tools": f"tools{_tools_version()}-b{args.budget}-k{args.top_k}"}[args.agent]
    if set_name != "golden":
        label = f"{label}_{set_name}"
    started = datetime.now(timezone.utc)
    jobs = [(task, run) for run in range(1, args.runs + 1) for task in tasks]
    print(f"Task set: {set_name}")
    print(f"Running {len(tasks)} tasks x {args.runs} runs = {len(jobs)} answers with {model} ...")

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(evaluate_one, agent, client, t, r, args.judge_model) for t, r in jobs]
        for i, future in enumerate(futures, 1):
            results.append(future.result())
            if i % 10 == 0 or i == len(futures):
                print(f"  {i}/{len(futures)} done")

    results.sort(key=lambda r: (r["task_id"], r["run"]))
    if args.agent != "naive":
        from app.db import SessionLocal
        from app.learning.patterns import annotate
        with SessionLocal() as session:
            annotate(results, set_name, session)
    summary = summarise(results)
    meta = {
        "label": label,
        "agent": args.agent,
        "budget": args.budget if args.agent != "naive" else None,
        "top_k": args.top_k if args.agent != "naive" else None,
        "lesson_threshold": args.lesson_threshold if args.agent in ("learning", "tools") else None,
        "tools_version": _tools_version() if args.agent == "tools" else None,
        "started_at": started.isoformat(timespec="seconds"),
        "agent_model": model,
        "judge_model": args.judge_model,
        "judge_version": scoring.JUDGE_VERSION,
        "temperature": agent.temperature,
        "runs": args.runs,
        "tasks": len(tasks),
        "golden_set_name": set_name,
        "golden_set_path": set_path.relative_to(EVAL_DIR.parent).as_posix()
        if set_path.is_absolute() and EVAL_DIR.parent in set_path.parents else str(set_path),
        "golden_set_version": golden_version,
        "golden_set_sha256": golden_sha,
        "corpus_docs": len(docs),
        "corpus_sha256": corpus_fingerprint(docs),
        "prices_per_million": PRICES_PER_MILLION,
        "partial_run": bool(args.limit),
    }

    out_dir = RESULTS_DIR / f"{started.strftime('%Y%m%d-%H%M%S')}_{label}"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(
        json.dumps({"meta": meta, "summary": summary, "results": results}, indent=2), encoding="utf-8")
    (out_dir / "report.md").write_text(to_markdown(meta, summary, results), encoding="utf-8")

    print_headline(summary, out_dir)
    return {"meta": meta, "summary": summary, "results": results, "out_dir": out_dir}


if __name__ == "__main__":
    main()
