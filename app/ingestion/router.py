"""HTTP endpoints for ingestion and the conflict review queue."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.governance import service
from app.ingestion import review
from app.ingestion.pipeline import DEFAULT_PROJECT, ingest_folder
from app.retrieval.deps import get_embedder

router = APIRouter(tags=["ingestion"])


class IngestRequest(BaseModel):
    folder: str = Field(description="Folder of .md documents on the server, e.g. eval/corpus")
    project_id: str = DEFAULT_PROJECT


class Decision(BaseModel):
    by: str = Field(min_length=1, max_length=100)
    note: str | None = None


@router.post("/ingest")
def ingest(data: IngestRequest, session: Session = Depends(get_session), embedder=Depends(get_embedder)):
    folder = Path(data.folder)
    if not folder.is_dir():
        raise HTTPException(404, f"Folder not found: {data.folder}")
    stats = ingest_folder(session, folder, embedder, project_id=data.project_id)
    return {"created": stats.created, "updated": stats.updated,
            "unchanged": len(stats.unchanged), "embedded": stats.embedded}


@router.get("/review")
def list_review(status: str | None = "pending", session: Session = Depends(get_session)):
    return [review.describe(session, item) for item in review.list_items(session, status)]


def _decide(fn, session, review_id, data):
    try:
        return review.describe(session, fn(session, review_id, data.by, data.note))
    except review.ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc
    except service.GovernanceError as exc:
        raise HTTPException(409, f"{type(exc).__name__}: {exc}") from exc


@router.post("/review/{review_id}/approve")
def approve(review_id: int, data: Decision, session: Session = Depends(get_session)):
    return _decide(review.approve, session, review_id, data)


@router.post("/review/{review_id}/reject")
def reject(review_id: int, data: Decision, session: Session = Depends(get_session)):
    return _decide(review.reject, session, review_id, data)
