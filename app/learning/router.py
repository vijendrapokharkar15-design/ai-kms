"""HTTP endpoints for reporting and listing errors."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.learning.capture import Mistake, capture
from app.learning.deps import get_classifier
from app.learning.review import list_errors
from app.retrieval.deps import get_embedder

router = APIRouter(tags=["errors"])


class ErrorReport(BaseModel):
    question: str = Field(min_length=1)
    wrong_answer: str = Field(min_length=1)
    correction: str = Field(min_length=1, description="What the right answer is")
    reported_by: str = Field(min_length=1, max_length=100)
    project_id: str = "quillmere"


@router.post("/errors", status_code=201)
def report_error(data: ErrorReport, session: Session = Depends(get_session),
                 classifier=Depends(get_classifier), embedder=Depends(get_embedder)):
    mistake = Mistake(question=data.question, wrong_answer=data.wrong_answer, expected_answer=data.correction,
                      occurrence=f"report:{uuid.uuid4()}", source=f"user-report:{data.reported_by}")
    result = capture(session, [mistake], classifier, embedder, project_id=data.project_id,
                     actor=data.reported_by)
    if result.created:
        return {"status": "created", "ref": result.created[0]}
    if result.merged:
        return {"status": "merged", "ref": result.merged[0][1]}
    raise HTTPException(409, "Already captured")


@router.get("/errors")
def get_errors(status: str | None = None, project_id: str = "quillmere", session: Session = Depends(get_session)):
    return [{"ref": r.ref, "status": r.lifecycle_status, "category": r.content.get("error_category"),
             "recurrence_count": r.content.get("recurrence_count", 1), "description": r.content.get("description"),
             "root_cause": r.content.get("root_cause"),
             "suggested_lesson_class": r.content.get("suggested_lesson_class"),
             "occurrences": r.content.get("occurrences", [])}
            for r in list_errors(session, status, project_id)]


class PreflightRequest(BaseModel):
    task: str = Field(min_length=1)
    project_id: str = "quillmere"
    max_lessons: int = Field(default=3, ge=1, le=10)
    min_similarity: float = Field(default=0.30, ge=0, le=1)


@router.post("/preflight")
def preflight_check(data: PreflightRequest, session: Session = Depends(get_session), embedder=Depends(get_embedder)):
    """What an agent calls before acting: lessons from past mistakes relevant to this task."""
    from app.learning.preflight import relevant_lessons
    hits = relevant_lessons(session, data.task, embedder, project_id=data.project_id,
                            max_lessons=data.max_lessons, min_similarity=data.min_similarity)
    return [{"ref": h.ref, "category": h.category, "lesson": h.lesson, "similarity": h.similarity} for h in hits]


@router.get("/lessons")
def get_lessons(status: str | None = None, project_id: str = "quillmere", session: Session = Depends(get_session)):
    from app.learning.lessons import list_lessons
    return [{"ref": r.ref, "status": r.lifecycle_status, "category": r.content.get("error_category"),
             "lesson": r.content.get("lesson"), "applies_when": r.content.get("applies_when"),
             "source_errors": r.content.get("source_errors", []), "usage_count": r.usage_count}
            for r in list_lessons(session, status, project_id)]
