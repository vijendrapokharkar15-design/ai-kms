"""Type-specific content schemas.

Each record type stores its specific fields in records.content (JSONB).
These schemas validate that content before anything reaches the database,
so a decision without a rationale or an error without a root cause is rejected.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.governance.enums import RecordType


class _Content(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


LessonClass = Literal[
    "one_time_correction",
    "reusable_lesson",
    "permanent_rule",
    "model_limitation",
    "knowledge_gap",
    "process_failure",
]


class KnowledgeContent(_Content):
    body: str = Field(min_length=1)
    key_facts: list[str] = Field(default_factory=list)
    # Set by the ingestion pipeline for handbook sections:
    document: str | None = None        # source file name
    document_title: str | None = None
    section: str | None = None
    effective_date: str | None = None  # ISO date the source document took effect
    content_hash: str | None = None    # SHA-256 of the section text, for idempotent re-ingestion


class DecisionContent(_Content):
    decision: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    alternatives_considered: list[str] = Field(default_factory=list)
    expected_outcome: str | None = None


class ErrorContent(_Content):
    description: str = Field(min_length=1)
    error_category: str = Field(min_length=1)
    root_cause: str = Field(min_length=1)
    corrective_action: str | None = None
    preventive_action: str | None = None
    related_task: str | None = None
    recurrence_count: int = Field(default=1, ge=1)
    resolution_status: Literal["open", "mitigated", "resolved"] = "open"
    # Evidence and triage, set by error capture:
    occurrences: list[str] = Field(default_factory=list)  # e.g. "20261204-133126_rag-b1500-k8:T28"
    question: str | None = None
    wrong_answer: str | None = None
    expected_answer: str | None = None
    suggested_lesson_class: LessonClass | None = None




class LessonContent(_Content):
    lesson: str = Field(min_length=1)
    lesson_class: LessonClass
    evidence_count: int = Field(default=1, ge=1)
    applies_when: str | None = None          # short description of the situations it is for
    error_category: str | None = None
    source_errors: list[str] = Field(default_factory=list)   # ERR refs it was derived from
    example_questions: list[str] = Field(default_factory=list)


class ContextSnapshotContent(_Content):
    task: str = Field(min_length=1)
    record_ids_used: list[str] = Field(default_factory=list)
    token_count: int = Field(ge=0)
    outcome: str | None = None
    lesson_refs_used: list[str] = Field(default_factory=list)


CONTENT_SCHEMAS: dict[RecordType, type[_Content]] = {
    RecordType.KNOWLEDGE: KnowledgeContent,
    RecordType.DECISION: DecisionContent,
    RecordType.ERROR: ErrorContent,
    RecordType.LESSON: LessonContent,
    RecordType.CONTEXT_SNAPSHOT: ContextSnapshotContent,
}


def validate_content(record_type: RecordType | str, content: dict) -> dict:
    """Validate and normalise content for a record type. Raises pydantic.ValidationError."""
    schema = CONTENT_SCHEMAS[RecordType(record_type)]
    return schema.model_validate(content).model_dump(mode="json")
