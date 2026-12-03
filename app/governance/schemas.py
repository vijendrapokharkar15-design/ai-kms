"""Request and response schemas for the records API."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.governance.enums import (
    AccessLevel,
    EpistemicStatus,
    LifecycleStatus,
    RecordType,
    RelationType,
    ValidationStatus,
)


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RecordCreate(_In):
    record_type: RecordType
    title: str = Field(min_length=1, max_length=300)
    summary: str = Field(min_length=1)
    source: str = Field(min_length=1, max_length=200)
    epistemic_status: EpistemicStatus
    confidence_score: float = Field(ge=0, le=1)
    content: dict
    actor: str = Field(min_length=1, max_length=100, description="Who is creating the record")

    description: str | None = None
    category: str | None = None
    project_id: str | None = None
    source_reference: str | None = None
    tags: list[str] = Field(default_factory=list)
    expiry_date: date | None = None
    review_date: date | None = None
    access_level: AccessLevel = AccessLevel.INTERNAL
    reason: str | None = None


class RecordUpdate(_In):
    """Only the fields you send are changed. Each update creates a new version."""

    actor: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, description="Why the change is being made")
    expected_version: int | None = Field(default=None, ge=1, description="Reject if the record changed meanwhile")
    approved_by: str | None = None

    title: str | None = Field(default=None, min_length=1, max_length=300)
    summary: str | None = Field(default=None, min_length=1)
    source: str | None = None
    epistemic_status: EpistemicStatus | None = None
    confidence_score: float | None = Field(default=None, ge=0, le=1)
    content: dict | None = None
    description: str | None = None
    category: str | None = None
    project_id: str | None = None
    source_reference: str | None = None
    tags: list[str] | None = None
    expiry_date: date | None = None
    review_date: date | None = None
    access_level: AccessLevel | None = None
    validation_status: ValidationStatus | None = None


class TransitionRequest(_In):
    target_status: LifecycleStatus
    actor: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1)
    approved_by: str | None = None


class SupersedeRequest(_In):
    """Creates a replacement record and marks the old one superseded."""

    replacement: RecordCreate
    reason: str = Field(min_length=1)


class RollbackRequest(_In):
    to_version: int = Field(ge=1)
    actor: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1)
    approved_by: str | None = None


class RelationCreate(_In):
    target_id: uuid.UUID
    relation_type: RelationType
    actor: str = Field(min_length=1, max_length=100)


class RecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    record_id: uuid.UUID
    ref: str
    record_type: str
    title: str
    summary: str
    source: str
    created_by: str
    version: int
    lifecycle_status: str
    validation_status: str
    epistemic_status: str
    confidence_score: float
    content: dict
    created_at: datetime
    updated_at: datetime
    description: str | None
    category: str | None
    project_id: str | None
    source_reference: str | None
    tags: list[str]
    expiry_date: date | None
    review_date: date | None
    supersedes_id: uuid.UUID | None
    access_level: str
    usage_count: int
    last_accessed: datetime | None


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    snapshot: dict
    changed_by: str
    change_reason: str | None
    created_at: datetime


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    audit_id: int
    occurred_at: datetime
    actor: str
    action: str
    record_id: uuid.UUID | None
    version: int | None
    reason: str | None
    approved_by: str | None
    details: dict


class RelationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_id: uuid.UUID
    target_id: uuid.UUID
    relation_type: str
    created_by: str
    created_at: datetime


class SupersedeOut(BaseModel):
    old: RecordOut
    new: RecordOut
