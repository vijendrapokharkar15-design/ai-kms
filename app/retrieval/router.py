"""HTTP endpoints for search and context building (what an agent calls)."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.retrieval.context import DEFAULT_BUDGET, build_context
from app.retrieval.deps import get_embedder
from app.retrieval.search import hybrid_search

router = APIRouter(tags=["retrieval"])


class ContextRequest(BaseModel):
    task: str = Field(min_length=1)
    budget: int = Field(default=DEFAULT_BUDGET, ge=100, le=20000)
    top_k: int = Field(default=8, ge=1, le=50)
    project_id: str | None = None
    save_snapshot: bool = True


def _hit(h) -> dict:
    return {"ref": h.ref, "record_id": str(h.record_id), "title": h.title, "document": h.document,
            "section": h.section, "effective_date": h.effective_date, "score": round(h.score, 5),
            "similarity": h.similarity, "vector_rank": h.vector_rank, "keyword_rank": h.keyword_rank,
            "signals": h.signals}


@router.get("/search")
def search(q: str = Query(min_length=1), k: int = Query(8, ge=1, le=50), project_id: str | None = None,
           session: Session = Depends(get_session), embedder=Depends(get_embedder)):
    return [_hit(h) for h in hybrid_search(session, q, embedder, k=k, project_id=project_id)]


@router.post("/context")
def context(data: ContextRequest, session: Session = Depends(get_session), embedder=Depends(get_embedder)):
    pkg = build_context(session, data.task, embedder, budget=data.budget, top_k=data.top_k,
                        project_id=data.project_id, save_snapshot=data.save_snapshot)
    return {"task": pkg.task, "tokens": pkg.tokens, "budget": pkg.budget, "snapshot_ref": pkg.snapshot_ref,
            "refs": pkg.refs, "dropped": pkg.dropped, "documents": pkg.documents,
            "context": pkg.text, "hits": [_hit(h) for h in pkg.hits]}
