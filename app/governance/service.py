"""The governance gate: the ONLY code allowed to write control records.

Every action runs in one transaction: the record change, its version snapshot
and its audit entry are committed together or not at all.
"""

import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone

from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.governance import lifecycle
from app.governance.content import validate_content
from app.governance.enums import (
    REF_PREFIX,
    AuditAction,
    LifecycleStatus,
    RecordType,
    RelationType,
    ValidationStatus,
)
from app.governance.models import AuditLog, Record, RecordRelation, RecordVersion
from app.governance.schemas import (
    RecordCreate,
    RecordUpdate,
    RelationCreate,
    RollbackRequest,
    TransitionRequest,
)

# Fields a rollback restores. Lifecycle state is NOT rolled back: it has its own rules.
RESTORABLE_FIELDS = (
    "title", "summary", "source", "epistemic_status", "confidence_score", "content",
    "description", "category", "project_id", "source_reference", "tags",
    "expiry_date", "review_date", "access_level",
)


# ---------- errors (mapped to HTTP codes in the API layer) ----------

class GovernanceError(Exception):
    """Base class for governance rule violations."""


class NotFound(GovernanceError):
    pass


class InvalidContent(GovernanceError):
    pass


class InvalidTransition(GovernanceError):
    pass


class ApprovalRequired(GovernanceError):
    pass


class VersionConflict(GovernanceError):
    pass


class FrozenRecord(GovernanceError):
    pass


# ---------- helpers ----------

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _json_value(value):
    if isinstance(value, (uuid.UUID, date, datetime)):
        return value.isoformat() if not isinstance(value, uuid.UUID) else str(value)
    return value


def _snapshot(record: Record) -> dict:
    cols = [c.name for c in Record.__table__.columns]
    return {c: _json_value(getattr(record, c)) for c in cols}


def _validate(record_type: str, content: dict) -> dict:
    try:
        return validate_content(record_type, content)
    except ValidationError as exc:
        raise InvalidContent(exc.errors(include_url=False)) from exc


def _next_ref(session: Session, record_type: RecordType) -> str:
    n = session.execute(text("SELECT nextval('record_ref_seq')")).scalar_one()
    return f"{REF_PREFIX[record_type]}-{n:06d}"


def _write_version(session: Session, record: Record, actor: str, reason: str | None) -> None:
    session.add(RecordVersion(
        record_id=record.record_id,
        version=record.version,
        snapshot=_snapshot(record),
        changed_by=actor,
        change_reason=reason,
    ))


def _audit(session: Session, *, actor: str, action: AuditAction, record: Record | None,
           reason: str | None = None, approved_by: str | None = None, details: dict | None = None) -> None:
    session.add(AuditLog(
        actor=actor,
        action=action.value,
        record_id=record.record_id if record else None,
        version=record.version if record else None,
        reason=reason,
        approved_by=approved_by,
        details=details or {},
    ))


def _get_for_update(session: Session, record_id: uuid.UUID) -> Record:
    record = session.execute(
        select(Record).where(Record.record_id == record_id).with_for_update()
    ).scalar_one_or_none()
    if record is None:
        raise NotFound(f"Record {record_id} not found")
    return record


def _build_record(session: Session, data: RecordCreate) -> Record:
    content = _validate(data.record_type, data.content)
    return Record(
        record_id=uuid.uuid4(),
        ref=_next_ref(session, data.record_type),
        record_type=data.record_type.value,
        title=data.title,
        summary=data.summary,
        source=data.source,
        created_by=data.actor,
        version=1,
        lifecycle_status=LifecycleStatus.CAPTURED.value,
        validation_status=ValidationStatus.UNVERIFIED.value,
        epistemic_status=data.epistemic_status.value,
        confidence_score=data.confidence_score,
        content=content,
        description=data.description,
        category=data.category,
        project_id=data.project_id,
        source_reference=data.source_reference,
        tags=data.tags,
        expiry_date=data.expiry_date,
        review_date=data.review_date,
        access_level=data.access_level.value,
        created_at=_now(),
        updated_at=_now(),
    )


@contextmanager
def _transaction(session: Session):
    """One atomic unit of work, even if the session already ran reads."""
    if session.in_transaction():
        with session.begin_nested():
            yield
        session.commit()
    else:
        with session.begin():
            yield


# ---------- reads ----------

def get_record(session: Session, record_id: uuid.UUID) -> Record:
    record = session.get(Record, record_id)
    if record is None:
        raise NotFound(f"Record {record_id} not found")
    return record


def list_versions(session: Session, record_id: uuid.UUID) -> list[RecordVersion]:
    get_record(session, record_id)
    return list(session.execute(
        select(RecordVersion).where(RecordVersion.record_id == record_id).order_by(RecordVersion.version)
    ).scalars())


def list_audit(session: Session, record_id: uuid.UUID) -> list[AuditLog]:
    get_record(session, record_id)
    return list(session.execute(
        select(AuditLog).where(AuditLog.record_id == record_id).order_by(AuditLog.audit_id)
    ).scalars())


def list_relations(session: Session, record_id: uuid.UUID) -> list[RecordRelation]:
    get_record(session, record_id)
    return list(session.execute(
        select(RecordRelation).where(
            (RecordRelation.source_id == record_id) | (RecordRelation.target_id == record_id)
        )
    ).scalars())


# ---------- writes ----------

def create_record(session: Session, data: RecordCreate) -> Record:
    with _transaction(session):
        record = _build_record(session, data)
        session.add(record)
        session.flush()
        _write_version(session, record, data.actor, data.reason or "created")
        _audit(session, actor=data.actor, action=AuditAction.CREATE, record=record, reason=data.reason or "created",
               details={"ref": record.ref, "record_type": record.record_type})
    return record


def update_record(session: Session, record_id: uuid.UUID, data: RecordUpdate) -> Record:
    with _transaction(session):
        record = _get_for_update(session, record_id)
        if LifecycleStatus(record.lifecycle_status) in lifecycle.FROZEN_STATES:
            raise FrozenRecord(f"Record is {record.lifecycle_status} and can no longer be edited")
        if data.expected_version is not None and data.expected_version != record.version:
            raise VersionConflict(
                f"Record is at version {record.version}, expected {data.expected_version}"
            )

        changes = data.model_dump(
            exclude_unset=True, exclude={"actor", "reason", "expected_version", "approved_by"}
        )
        if "content" in changes:
            changes["content"] = _validate(record.record_type, changes["content"])

        new_epistemic = changes.get("epistemic_status", record.epistemic_status)
        new_content = changes.get("content", record.content)
        if lifecycle.update_needs_approval(record.lifecycle_status, record.epistemic_status, record.content,
                                           str(new_epistemic), new_content, record.record_type) \
                and not data.approved_by:
            raise ApprovalRequired("Changing an active operational rule or lesson needs approved_by")

        diff = {}
        for field, new_value in changes.items():
            new_value = new_value.value if hasattr(new_value, "value") else new_value
            old_value = getattr(record, field)
            if old_value != new_value:
                diff[field] = {"old": _json_value(old_value), "new": _json_value(new_value)}
                setattr(record, field, new_value)

        if not diff:
            return record  # nothing changed: no new version, no audit noise

        record.version += 1
        record.updated_at = _now()
        session.flush()
        _write_version(session, record, data.actor, data.reason)
        _audit(session, actor=data.actor, action=AuditAction.UPDATE, record=record, reason=data.reason,
               approved_by=data.approved_by, details={"changes": diff})
    return record


def transition_record(session: Session, record_id: uuid.UUID, data: TransitionRequest) -> Record:
    with _transaction(session):
        record = _get_for_update(session, record_id)
        current, target = LifecycleStatus(record.lifecycle_status), data.target_status

        if target in lifecycle.SUPERSEDE_ONLY:
            raise InvalidTransition("Use the supersede action to replace a record")
        if not lifecycle.is_allowed(current, target):
            raise InvalidTransition(f"Cannot move from {current.value} to {target.value}")
        if lifecycle.transition_needs_approval(current, target, record.epistemic_status, record.content,
                                               record.record_type) and not data.approved_by:
            raise ApprovalRequired(f"Moving from {current.value} to {target.value} needs approved_by")

        record.lifecycle_status = target.value
        if data.approved_by and target in (LifecycleStatus.VALIDATED, LifecycleStatus.ACTIVE):
            record.validation_status = ValidationStatus.HUMAN_APPROVED.value
        elif target == LifecycleStatus.VALIDATED and record.validation_status == ValidationStatus.UNVERIFIED:
            record.validation_status = ValidationStatus.AUTO_VALIDATED.value

        record.version += 1
        record.updated_at = _now()
        session.flush()
        _write_version(session, record, data.actor, data.reason)
        _audit(session, actor=data.actor, action=AuditAction.TRANSITION, record=record, reason=data.reason,
               approved_by=data.approved_by, details={"from": current.value, "to": target.value})
    return record


def supersede_record(session: Session, record_id: uuid.UUID, replacement: RecordCreate,
                     reason: str) -> tuple[Record, Record]:
    with _transaction(session):
        old = _get_for_update(session, record_id)
        if LifecycleStatus(old.lifecycle_status) in lifecycle.FROZEN_STATES:
            raise FrozenRecord(f"Record is {old.lifecycle_status} and cannot be superseded")
        if replacement.record_type.value != old.record_type:
            raise InvalidContent("Replacement must be the same record type")

        new = _build_record(session, replacement)
        new.supersedes_id = old.record_id
        session.add(new)
        session.flush()
        _write_version(session, new, replacement.actor, reason)

        previous_status = old.lifecycle_status
        old.lifecycle_status = LifecycleStatus.SUPERSEDED.value
        old.version += 1
        old.updated_at = _now()
        session.flush()
        _write_version(session, old, replacement.actor, reason)

        session.add(RecordRelation(source_id=new.record_id, target_id=old.record_id,
                                   relation_type=RelationType.SUPERSEDES.value, created_by=replacement.actor))

        _audit(session, actor=replacement.actor, action=AuditAction.CREATE, record=new, reason=reason,
               details={"ref": new.ref, "record_type": new.record_type, "supersedes": old.ref})
        _audit(session, actor=replacement.actor, action=AuditAction.SUPERSEDE, record=old, reason=reason,
               details={"from": previous_status, "superseded_by": new.ref})
    return old, new


def rollback_record(session: Session, record_id: uuid.UUID, data: RollbackRequest) -> Record:
    if not data.approved_by:
        raise ApprovalRequired("Rollback needs approved_by")
    with _transaction(session):
        record = _get_for_update(session, record_id)
        if LifecycleStatus(record.lifecycle_status) in lifecycle.FROZEN_STATES:
            raise FrozenRecord(f"Record is {record.lifecycle_status} and cannot be rolled back")
        if data.to_version >= record.version:
            raise InvalidTransition(f"Can only roll back to an earlier version than {record.version}")

        target = session.execute(
            select(RecordVersion).where(RecordVersion.record_id == record_id,
                                        RecordVersion.version == data.to_version)
        ).scalar_one_or_none()
        if target is None:
            raise NotFound(f"Version {data.to_version} not found")

        snap = target.snapshot
        for field in RESTORABLE_FIELDS:
            value = snap.get(field)
            if field in ("expiry_date", "review_date") and value:
                value = date.fromisoformat(value)
            setattr(record, field, value)

        record.version += 1
        record.updated_at = _now()
        session.flush()
        _write_version(session, record, data.actor, data.reason)
        _audit(session, actor=data.actor, action=AuditAction.ROLLBACK, record=record, reason=data.reason,
               approved_by=data.approved_by, details={"restored_version": data.to_version})
    return record


def relate_records(session: Session, source_id: uuid.UUID, data: RelationCreate) -> RecordRelation:
    with _transaction(session):
        source = _get_for_update(session, source_id)
        get_record(session, data.target_id)
        if source_id == data.target_id:
            raise InvalidContent("A record cannot be related to itself")
        existing = session.get(RecordRelation, (source_id, data.target_id, data.relation_type.value))
        if existing:
            return existing
        relation = RecordRelation(source_id=source_id, target_id=data.target_id,
                                  relation_type=data.relation_type.value, created_by=data.actor)
        session.add(relation)
        _audit(session, actor=data.actor, action=AuditAction.RELATE, record=source,
               details={"target_id": str(data.target_id), "relation_type": data.relation_type.value})
    return relation


def link_supersession(session: Session, old_id: uuid.UUID, new_id: uuid.UUID, *, actor: str,
                      approved_by: str | None, reason: str) -> Record:
    """Mark an existing record as superseded by another existing record (e.g. an approved conflict).

    Unlike supersede_record, the replacement already exists. Always needs a human approver.
    """
    if not approved_by:
        raise ApprovalRequired("Marking a record as superseded needs approved_by")
    with _transaction(session):
        old = _get_for_update(session, old_id)
        new = get_record(session, new_id)
        if old_id == new_id:
            raise InvalidContent("A record cannot supersede itself")
        if LifecycleStatus(old.lifecycle_status) in lifecycle.FROZEN_STATES:
            raise FrozenRecord(f"Record is already {old.lifecycle_status}")
        if new.record_type != old.record_type:
            raise InvalidContent("Records must be the same type")
        if LifecycleStatus(new.lifecycle_status) != LifecycleStatus.ACTIVE:
            raise InvalidTransition("The replacing record must be active")

        previous_status = old.lifecycle_status
        old.lifecycle_status = LifecycleStatus.SUPERSEDED.value
        old.version += 1
        old.updated_at = _now()
        session.flush()
        _write_version(session, old, actor, reason)

        if session.get(RecordRelation, (new.record_id, old.record_id, RelationType.SUPERSEDES.value)) is None:
            session.add(RecordRelation(source_id=new.record_id, target_id=old.record_id,
                                       relation_type=RelationType.SUPERSEDES.value, created_by=actor))
        _audit(session, actor=actor, action=AuditAction.SUPERSEDE, record=old, reason=reason,
               approved_by=approved_by, details={"from": previous_status, "superseded_by": new.ref})
    return old
