"""Re-grades saved answers with the CURRENT judge, without calling the agent again.

Use it when the grading rules change: the agent's answers stay identical, so the
comparison is fair, and it only costs the judge calls.

Usage:
    python -m app.evaluation.rescore eval/results/20261204-121142_naive-baseline
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.config import get_settings
from app.evaluation import scoring
from app.evaluation.dataset import load_golden_set, resolve_task_set
from app.evaluation.report import summarise, to_markdown
from app.evaluation.run_baseline import print_headline, score_answer


def main(argv=None, client=None) -> dict:
    parser = argparse.ArgumentParser(description="Re-grade saved answers with the current judge.")
    parser.add_argument("results_dir", help="Folder containing results.json from an earlier run")
    parser.add_argument("--judge-model", default=None, help="Judge model (default: same as the original run)")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)

    source = Path(args.results_dir)
    data = json.loads((source / "results.json").read_text(encoding="utf-8"))
    meta, old_results = data["meta"], data["results"]

    _, set_path = resolve_task_set(meta.get("golden_set_name", "golden"))
    tasks, golden_sha, _ = load_golden_set(set_path)
    if golden_sha != meta["golden_set_sha256"]:
        sys.exit("The golden set has changed since this run, so re-scoring would not be a fair comparison.")
    by_id = {t.id: t for t in tasks}

    if client is None:
        settings = get_settings()
        if not settings.openai_api_key or settings.openai_api_key.startswith("sk-your"):
            sys.exit("Set OPENAI_API_KEY in .env first.")
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)

    judge_model = args.judge_model or meta["judge_model"]
    print(f"Re-scoring {len(old_results)} saved answers with judge {judge_model} "
          f"(grading rules {scoring.JUDGE_VERSION}) ...")

    def rescore(row: dict) -> dict:
        new = dict(row)
        new.update(score_answer(client, by_id[row["task_id"]], row["answer"], judge_model))
        new["previous_label"] = row["label"]
        return new

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(rescore, old_results))

    summary = summarise(results)
    changed = [r for r in results if r["label"] != r["previous_label"]]
    new_meta = {
        **meta,
        "judge_model": judge_model,
        "judge_version": scoring.JUDGE_VERSION,
        "rescored_from": source.name,
        "previous_judge_version": meta.get("judge_version", "v1"),
    }

    out_dir = source.parent / f"{source.name}_rescored-{scoring.JUDGE_VERSION}"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(
        json.dumps({"meta": new_meta, "summary": summary, "results": results}, indent=2), encoding="utf-8")

    report = to_markdown(new_meta, summary, results)
    if changed:
        lines = ["", f"## Labels changed by re-scoring ({len(changed)} answers)", "",
                 "| Task | Run | Before | After | Judge reason |", "|---|---|---|---|---|"]
        for r in sorted(changed, key=lambda x: (x["task_id"], x["run"])):
            reason = r["judge_reason"].replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['task_id']} | {r['run']} | {r['previous_label']} | {r['label']} | {reason} |")
        report += "\n" + "\n".join(lines) + "\n"
    (out_dir / "report.md").write_text(report, encoding="utf-8")

    print(f"Labels changed: {len(changed)} of {len(results)}")
    print_headline(summary, out_dir)
    return {"meta": new_meta, "summary": summary, "results": results, "out_dir": out_dir, "changed": changed}


if __name__ == "__main__":
    main()
