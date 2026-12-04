"""Human review of captured errors: check the proposed root cause, correct it, then validate or reject.

Usage:
    python -m app.learning.review list                    # captured errors, most frequent first
    python -m app.learning.review list --status all
    python -m app.learning.review show ERR-000123
    python -m app.learning.review edit ERR-000123 --by vijendra --root-cause "..." [--category X] [--lesson-class X]
    python -m app.learning.review validate ERR-000123 --by vijendra
    python -m app.learning.review reject ERR-000123 --by vijendra --note "judge was wrong"
"""

import argparse
import sys
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.governance import service
from app.governance.enums import LifecycleStatus, RecordType
from app.governance.models import Record
from app.governance.schemas import RecordUpdate, TransitionRequest
from app.learning.capture import ERROR_CATEGORIES, LESSON_CLASSES


class ReviewError(Exception):
    pass


def get_error(session: Session, ref: str) -> Record:
    rec = session.execute(select(Record).where(Record.ref == ref.upper())).scalar_one_or_none()
    if rec is None or rec.record_type != RecordType.ERROR.value:
        raise ReviewError(f"No error record {ref}")
    return rec


def list_errors(session: Session, status: str | None = "captured", project_id: str = "quillmere") -> list[Record]:
    query = select(Record).where(Record.record_type == RecordType.ERROR.value, Record.project_id == project_id)
    if status:
        query = query.where(Record.lifecycle_status == status)
    rows = list(session.execute(query).scalars())
    return sorted(rows, key=lambda r: (-r.content.get("recurrence_count", 1), r.ref))


RESOLUTIONS = ("open", "mitigated", "resolved")


def edit(session: Session, ref: str, by: str, root_cause: str | None = None, category: str | None = None,
         lesson_class: str | None = None, preventive_action: str | None = None,
         resolution: str | None = None, note: str | None = None) -> Record:
    rec = get_error(session, ref)
    if category and category not in ERROR_CATEGORIES:
        raise ReviewError(f"Unknown category {category}. Choose from: {', '.join(ERROR_CATEGORIES)}")
    if lesson_class and lesson_class not in LESSON_CLASSES:
        raise ReviewError(f"Unknown lesson class {lesson_class}. Choose from: {', '.join(LESSON_CLASSES)}")
    if resolution and resolution not in RESOLUTIONS:
        raise ReviewError(f"Unknown resolution {resolution}. Choose from: {', '.join(RESOLUTIONS)}")
    content = dict(rec.content)
    changes = []
    for key, value in (("root_cause", root_cause), ("error_category", category),
                       ("suggested_lesson_class", lesson_class), ("preventive_action", preventive_action),
                       ("resolution_status", resolution)):
        if value:
            content[key] = value
            changes.append(key)
    if resolution and note:
        # keep the evidence for the resolution next to the error itself
        previous = content.get("corrective_action") or ""
        content["corrective_action"] = f"{previous}\n[{resolution}] {note}".strip()
    if not changes:
        raise ReviewError("Nothing to change")
    return service.update_record(session, rec.record_id, RecordUpdate(
        actor=by, reason=note or f"Human review edited {', '.join(changes)}", content=content,
        category=category or rec.category))


def validate(session: Session, ref: str, by: str, note: str | None = None) -> Record:
    rec = get_error(session, ref)
    if rec.lifecycle_status != LifecycleStatus.CAPTURED.value:
        raise ReviewError(f"{ref} is {rec.lifecycle_status}, not captured")
    return service.transition_record(session, rec.record_id, TransitionRequest(
        target_status=LifecycleStatus.VALIDATED, actor=by, approved_by=by,
        reason=note or "Root cause checked by a human"))


def reject(session: Session, ref: str, by: str, note: str) -> Record:
    rec = get_error(session, ref)
    return service.transition_record(session, rec.record_id, TransitionRequest(
        target_status=LifecycleStatus.ARCHIVED, actor=by, reason=f"Rejected in review: {note}"))


def seen_in(occurrences: list[str]) -> str:
    """['run1:T28', 'run2:T28', 'run1:T29'] -> 'T28 x2, T29'"""
    counts = Counter("report" if o.startswith("report:") else o.rsplit(":", 1)[-1] for o in occurrences)
    return ", ".join(f"{k} x{n}" if n > 1 else k for k, n in sorted(counts.items()))


def _print(rec: Record, full: bool = False) -> None:
    c = rec.content
    print(f"\n{rec.ref} [{rec.lifecycle_status}] {c.get('error_category')}  x{c.get('recurrence_count', 1)}"
          f"  suggested: {c.get('suggested_lesson_class')}  resolution: {c.get('resolution_status', 'open')}")
    print(f"  What:       {c.get('description')}")
    print(f"  Root cause: {c.get('root_cause')}")
    print(f"  Prevent:    {c.get('preventive_action')}")
    print(f"  Seen in:    {seen_in(c.get('occurrences', []))}")
    if full:
        print(f"  Question:   {c.get('question')}")
        print(f"  Wrong:      {c.get('wrong_answer')}")
        print(f"  Expected:   {c.get('expected_answer')}")
        print(f"  Correction: {c.get('corrective_action')}")
        print(f"  Occurrences:{c.get('occurrences')}")


def main(argv=None) -> None:
    from app.db import SessionLocal

    parser = argparse.ArgumentParser(description="Review captured errors.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list")
    p.add_argument("--status", default="captured", help="captured (default), validated, archived or all")
    p = sub.add_parser("show")
    p.add_argument("ref")
    p = sub.add_parser("edit")
    p.add_argument("ref")
    p.add_argument("--by", required=True)
    p.add_argument("--root-cause")
    p.add_argument("--category")
    p.add_argument("--lesson-class")
    p.add_argument("--preventive-action")
    p.add_argument("--resolution", help="open, mitigated or resolved")
    p.add_argument("--note", help="Why (recorded in the audit log)")
    for name in ("validate", "reject"):
        p = sub.add_parser(name)
        p.add_argument("ref")
        p.add_argument("--by", required=True)
        p.add_argument("--note", required=(name == "reject"))
    args = parser.parse_args(argv)

    with SessionLocal() as session:
        try:
            if args.command == "list":
                rows = list_errors(session, None if args.status == "all" else args.status)
                for rec in rows:
                    _print(rec)
                print(f"\n{len(rows)} error(s).")
            elif args.command == "show":
                _print(get_error(session, args.ref), full=True)
            elif args.command == "edit":
                _print(edit(session, args.ref, args.by, args.root_cause, args.category,
                            args.lesson_class, args.preventive_action, args.resolution, args.note))
            elif args.command == "validate":
                rec = validate(session, args.ref, args.by, args.note)
                print(f"Validated {rec.ref}.")
            elif args.command == "reject":
                rec = reject(session, args.ref, args.by, args.note)
                print(f"Rejected {rec.ref} (archived).")
        except (ReviewError, service.GovernanceError) as exc:
            sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
