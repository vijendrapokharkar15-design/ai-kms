"""Controlled vocabularies for control records.

Stored as plain strings with CHECK constraints in the database, so adding a
value later is a small migration rather than an enum type change.
"""

from enum import StrEnum


class RecordType(StrEnum):
    KNOWLEDGE = "knowledge"
    DECISION = "decision"
    ERROR = "error"
    LESSON = "lesson"
    CONTEXT_SNAPSHOT = "context_snapshot"


# Human-readable reference prefixes, e.g. ERR-000012
REF_PREFIX = {
    RecordType.KNOWLEDGE: "KN",
    RecordType.DECISION: "DEC",
    RecordType.ERROR: "ERR",
    RecordType.LESSON: "LES",
    RecordType.CONTEXT_SNAPSHOT: "CTX",
}


class LifecycleStatus(StrEnum):
    CAPTURED = "captured"
    PROCESSING = "processing"
    VALIDATED = "validated"
    ACTIVE = "active"
    UNDER_REVIEW = "under_review"
    SUPERSEDED = "superseded"
    ARCHIVED = "archived"
    DELETED = "deleted"  # soft delete: hidden from retrieval, kept for audit


class ValidationStatus(StrEnum):
    UNVERIFIED = "unverified"
    AUTO_VALIDATED = "auto_validated"
    HUMAN_APPROVED = "human_approved"
    REJECTED = "rejected"


class EpistemicStatus(StrEnum):
    """What kind of claim the record makes. Separates facts from assumptions."""

    RAW = "raw"
    VERIFIED_FACT = "verified_fact"
    ASSUMPTION = "assumption"
    TEMPORARY_CONTEXT = "temporary_context"
    OPERATIONAL_RULE = "operational_rule"


class AccessLevel(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    RESTRICTED = "restricted"


class RelationType(StrEnum):
    DERIVED_FROM = "derived_from"  # lesson derived_from error
    SUPERSEDES = "supersedes"
    USED = "used"  # context snapshot / decision used knowledge
    CAUSED_BY = "caused_by"
    PREVENTS = "prevents"  # lesson prevents error
    RELATED_TO = "related_to"
    CONTRADICTS = "contradicts"


class AuditAction(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    TRANSITION = "transition"
    SUPERSEDE = "supersede"
    ROLLBACK = "rollback"
    RELATE = "relate"


def values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]
