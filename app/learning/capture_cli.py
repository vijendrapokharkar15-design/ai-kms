"""Turn the failures of an evaluation run into error records.

Usage:
    python -m app.learning.capture_cli eval/results/<golden-set run folder>
    python -m app.learning.capture_cli eval/results/<run> --min-failed-runs 1

Holdout-set results are refused: the holdout set must never be used for learning.
"""

import argparse
import json
import sys
from pathlib import Path

from app.config import get_settings
from app.learning.capture import HoldoutGuardError, LLMErrorClassifier, capture, mistakes_from_results


def main(argv=None, classifier=None, embedder=None) -> dict:
    from app.db import SessionLocal

    parser = argparse.ArgumentParser(description="Capture errors from an evaluation run.")
    parser.add_argument("results_dir")
    parser.add_argument("--min-failed-runs", type=int, default=None,
                        help="Capture a task if it failed in at least this many runs (default: a majority)")
    parser.add_argument("--project", default="quillmere")
    args = parser.parse_args(argv)

    folder = Path(args.results_dir)
    data = json.loads((folder / "results.json").read_text(encoding="utf-8"))

    if classifier is None or embedder is None:
        settings = get_settings()
        if not settings.openai_api_key or settings.openai_api_key.startswith("sk-your"):
            sys.exit("Set OPENAI_API_KEY in .env first.")
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        classifier = classifier or LLMErrorClassifier(client)
        if embedder is None:
            from app.retrieval.embeddings import OpenAIEmbedder
            embedder = OpenAIEmbedder(client)

    with SessionLocal() as session:
        try:
            mistakes = mistakes_from_results(data, folder.name, session, args.min_failed_runs)
        except HoldoutGuardError as exc:
            sys.exit(f"Refused: {exc}")
        print(f"{len(mistakes)} failed task(s) to analyse from {folder.name}")
        result = capture(session, mistakes, classifier, embedder, project_id=args.project)

    print(f"New errors: {len(result.created)} {result.created}")
    print(f"Merged into existing errors (recurrences): {len(result.merged)}")
    for occurrence, ref in result.merged:
        print(f"  {occurrence} -> {ref}")
    if result.lessons_flagged:
        print(f"Lessons sent for review because their mistake recurred: {result.lessons_flagged}")
    if result.skipped:
        print(f"Already captured, skipped: {len(result.skipped)}")
    print("Review them with:  python -m app.learning.review list")
    return {"result": result, "mistakes": mistakes}


if __name__ == "__main__":
    main()
