"""API entry point. Run with: uvicorn app.main:app --reload"""

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_session
from app.governance.router import router as records_router
from app.ingestion.router import router as ingestion_router
from app.retrieval.router import router as retrieval_router
from app.learning.router import router as learning_router

app = FastAPI(
    title="AI Knowledge Management System",
    version="0.4.0",
    description="Long-term memory, error memory and learning engine for AI agents.",
)

app.include_router(records_router)
app.include_router(ingestion_router)
app.include_router(retrieval_router)
app.include_router(learning_router)


@app.get("/health")
def health(session: Session = Depends(get_session)) -> dict:
    """Confirms the API is up, the database answers, and pgvector is installed."""
    try:
        session.execute(text("SELECT 1"))
        has_vector = session.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
        ).scalar() is not None
    except Exception as exc:  # report, don't crash, so the problem is visible
        return {"status": "error", "database": "unreachable", "detail": str(exc)[:200]}

    return {
        "status": "ok" if has_vector else "degraded",
        "database": "connected",
        "pgvector": "installed" if has_vector else "missing",
    }
