"""Lifecycle rules: which state moves are allowed, and which need a human approver."""

from app.governance.enums import EpistemicStatus, LifecycleStatus as S, RecordType

ALLOWED_TRANSITIONS: dict[S, set[S]] = {
    S.CAPTURED: {S.PROCESSING, S.VALIDATED, S.ARCHIVED, S.DELETED},
    S.PROCESSING: {S.VALIDATED, S.CAPTURED, S.ARCHIVED, S.DELETED},
    S.VALIDATED: {S.ACTIVE, S.UNDER_REVIEW, S.ARCHIVED, S.DELETED},
    S.ACTIVE: {S.UNDER_REVIEW, S.ARCHIVED},
    S.UNDER_REVIEW: {S.ACTIVE, S.VALIDATED, S.ARCHIVED, S.DELETED},
    S.SUPERSEDED: {S.ARCHIVED},
    S.ARCHIVED: {S.ACTIVE, S.DELETED},
    S.DELETED: set(),
}

# "superseded" is reached only through the supersede action, never a plain transition.
SUPERSEDE_ONLY = {S.SUPERSEDED}

# States whose records can no longer be edited.
FROZEN_STATES = {S.SUPERSEDED, S.DELETED}


def is_allowed(current: S | str, target: S | str) -> bool:
    return S(target) in ALLOWED_TRANSITIONS[S(current)]


def is_operational_rule(epistemic_status: str, content: dict) -> bool:
    """A record counts as a rule if it is labelled one, or is a lesson classed as a permanent rule."""
    return (
        epistemic_status == EpistemicStatus.OPERATIONAL_RULE
        or content.get("lesson_class") == "permanent_rule"
    )


def transition_needs_approval(current: S | str, target: S | str, epistemic_status: str, content: dict,
                              record_type: str | None = None) -> bool:
    current, target = S(current), S(target)
    if target == S.ACTIVE and record_type == RecordType.LESSON:  # lessons change agent behaviour
        return True
    if target == S.DELETED:
        return True
    if current == S.ARCHIVED and target == S.ACTIVE:  # restoring retired knowledge
        return True
    if target == S.ACTIVE and is_operational_rule(epistemic_status, content):
        return True
    return False


def update_needs_approval(lifecycle_status: str, epistemic_status_before: str, content_before: dict,
                          epistemic_status_after: str, content_after: dict, record_type: str | None = None) -> bool:
    """Changing an active rule or lesson, or turning an active record into a rule, needs a human approver."""
    if S(lifecycle_status) != S.ACTIVE:
        return False
    if record_type == RecordType.LESSON:
        return True
    return is_operational_rule(epistemic_status_before, content_before) or is_operational_rule(
        epistemic_status_after, content_after
    )
