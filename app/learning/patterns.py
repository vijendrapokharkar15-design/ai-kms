"""Maps evaluation tasks to mistake patterns, so we can measure the REPEATED error rate:
how often the agent still fails on questions where error memory already knows the pattern.

- Holdout tasks carry an `error_pattern` label, written before any lesson existed.
- Golden tasks get the category of the validated error they appear in (via its occurrences).
- "Known" patterns are categories of validated or active errors that are lesson-worthy.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.evaluation.dataset import load_golden_set, resolve_task_set
from app.governance.enums import LifecycleStatus, RecordType
from app.governance.models import Record

LESSON_WORTHY = {"reusable_lesson"}


def known_patterns(session: Session, project_id: str = "quillmere") -> tuple[set[str], dict[str, str]]:
    """Returns (known categories, golden task id -> category)."""
    errors = session.execute(select(Record).where(
        Record.project_id == project_id,
        Record.record_type == RecordType.ERROR.value,
        Record.lifecycle_status.in_([LifecycleStatus.VALIDATED.value, LifecycleStatus.ACTIVE.value]),
    )).scalars().all()
    known, golden_map = set(), {}
    for e in errors:
        if e.content.get("suggested_lesson_class") not in LESSON_WORTHY:
            continue
        category = e.content.get("error_category")
        known.add(category)
        for occ in e.content.get("occurrences", []):
            golden_map.setdefault(occ.rsplit(":", 1)[-1], category)
    return known, golden_map


def task_patterns(task_set: str, golden_map: dict[str, str]) -> dict[str, str | None]:
    _, path = resolve_task_set(task_set)
    tasks, _, _ = load_golden_set(path)
    if task_set == "golden":
        return {t.id: golden_map.get(t.id) for t in tasks}
    return {t.id: t.error_pattern for t in tasks}


def annotate(results: list[dict], task_set: str, session: Session, project_id: str = "quillmere") -> set[str]:
    """Adds task_pattern / known_pattern / lesson_hit to each result row. Returns the known set."""
    known, golden_map = known_patterns(session, project_id)
    patterns = task_patterns(task_set, golden_map)
    for r in results:
        pattern = patterns.get(r["task_id"])
        r["task_pattern"] = pattern
        r["known_pattern"] = pattern in known
        if r.get("lesson_refs") is not None:
            r["lesson_hit"] = bool(pattern) and pattern in (r.get("lesson_categories") or [])
    return known
