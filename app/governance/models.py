"""ORM models for control records, versions, relations and the audit log.

Only app.governance.service may write to these tables.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.governance.enums import (
    AccessLevel,
    AuditAction,
    EpistemicStatus,
    LifecycleStatus,
    RecordType,
    RelationType,
    ValidationStatus,
    values,
)


def _in(column: str, enum_cls) -> str:
    allowed = ", ".join(f"'{v}'" for v in values(enum_cls))
    return f"{column} IN ({allowed})"


class Record(Base):
    """The control record: current state of one piece of knowledge."""

    __tablename__ = "records"
    __table_args__ = (
        CheckConstraint(_in("record_type", RecordType), name="ck_records_type"),
        CheckConstraint(_in("lifecycle_status", LifecycleStatus), name="ck_records_lifecycle"),
        CheckConstraint(_in("validation_status", ValidationStatus), name="ck_records_validation"),
        CheckConstraint(_in("epistemic_status", EpistemicStatus), name="ck_records_epistemic"),
        CheckConstraint(_in("access_level", AccessLevel), name="ck_records_access"),
        CheckConstraint("confidence_score >= 0 AND confidence_score <= 1", name="ck_records_confidence"),
        CheckConstraint("version >= 1", name="ck_records_version"),
    )

    record_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ref: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    record_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)

    # Mandatory control fields
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(200), nullable=False)
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    lifecycle_status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    validation_status: Mapped[str] = mapped_column(String(30), nullable=False)
    epistemic_status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    content: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Optional control fields
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(100), index=True)
    project_id: Mapped[str | None] = mapped_column(String(100), index=True)
    source_reference: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(50)), nullable=False, default=list)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    review_date: Mapped[date | None] = mapped_column(Date)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("records.record_id")
    )
    access_level: Mapped[str] = mapped_column(String(20), nullable=False, default=AccessLevel.INTERNAL.value)
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_accessed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RecordVersion(Base):
    """Immutable snapshot of a record at each version. Never updated or deleted."""

    __tablename__ = "record_versions"
    __table_args__ = (UniqueConstraint("record_id", "version", name="uq_record_versions_record_version"),)

    version_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("records.record_id"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    changed_by: Mapped[str] = mapped_column(String(100), nullable=False)
    change_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class RecordRelation(Base):
    """Typed link between two records (replaces a graph database for now)."""

    __tablename__ = "record_relations"
    __table_args__ = (
        CheckConstraint(_in("relation_type", RelationType), name="ck_relations_type"),
        CheckConstraint("source_id <> target_id", name="ck_relations_not_self"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("records.record_id"), primary_key=True
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("records.record_id"), primary_key=True, index=True
    )
    relation_type: Mapped[str] = mapped_column(String(30), primary_key=True)
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class AuditLog(Base):
    """Append-only log of every write. A database trigger blocks UPDATE, DELETE and TRUNCATE."""

    __tablename__ = "audit_log"
    __table_args__ = (CheckConstraint(_in("action", AuditAction), name="ck_audit_action"),)

    audit_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    record_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    version: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    approved_by: Mapped[str | None] = mapped_column(String(100))
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)


class ReviewItem(Base):
    """A conflict candidate (e.g. "this newer section may replace that older one") awaiting a human."""

    __tablename__ = "review_items"

    review_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    older_record_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("records.record_id"))
    newer_record_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("records.record_id"))
    similarity: Mapped[float | None] = mapped_column(Float)
    signal: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    decided_by: Mapped[str | None] = mapped_column(String(100))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
