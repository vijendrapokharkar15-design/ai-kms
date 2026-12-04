"""Ingest a folder of handbook documents, then look for conflicts to review.

Usage:
    python -m app.ingestion.ingest eval/corpus
    python -m app.ingestion.ingest eval/corpus --no-detect
"""

import argparse
import sys
from pathlib import Path

from app.config import get_settings
from app.ingestion.conflicts import LLMConflictChecker, detect_conflicts
from app.ingestion.pipeline import DEFAULT_PROJECT, ingest_folder


def main(argv=None, embedder=None, checker=None) -> dict:
    from app.db import SessionLocal

    parser = argparse.ArgumentParser(description="Ingest handbook documents.")
    parser.add_argument("folder", help="Folder of .md documents")
    parser.add_argument("--project", default=DEFAULT_PROJECT)
    parser.add_argument("--no-detect", action="store_true", help="Skip conflict detection")
    args = parser.parse_args(argv)

    folder = Path(args.folder)
    if not folder.is_dir():
        sys.exit(f"Folder not found: {folder}")

    if embedder is None or (checker is None and not args.no_detect):
        settings = get_settings()
        if not settings.openai_api_key or settings.openai_api_key.startswith("sk-your"):
            sys.exit("Set OPENAI_API_KEY in .env first.")
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        if embedder is None:
            from app.retrieval.embeddings import OpenAIEmbedder
            embedder = OpenAIEmbedder(client)
        if checker is None:
            checker = LLMConflictChecker(client)

    with SessionLocal() as session:
        stats = ingest_folder(session, folder, embedder, project_id=args.project)
        print(f"Sections: {len(stats.record_ids)}  |  created {len(stats.created)}  |  "
              f"updated {len(stats.updated)}  |  unchanged {len(stats.unchanged)}  |  embedded {stats.embedded}")
        found = []
        if not args.no_detect:
            found = detect_conflicts(session, checker, project_id=args.project)
            print(f"New conflict candidates for review: {len(found)}")
            if found:
                print("Review them with:  python -m app.ingestion.review list")
    return {"stats": stats, "review_items": found}


if __name__ == "__main__":
    main()
