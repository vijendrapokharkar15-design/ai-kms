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
