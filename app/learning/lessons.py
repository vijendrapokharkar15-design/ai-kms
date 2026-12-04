"""Lessons: short instructions drafted from human-validated errors, active only after approval.

The lesson text is the error's human-validated preventive action, not a fresh LLM paraphrase,
so what reaches the agent is exactly what a person checked.

Usage:
    python -m app.learning.lessons draft                  # one lesson per validated reusable error
    python -m app.learning.lessons list [--status all]
    python -m app.learning.lessons show LES-000123
    python -m app.learning.lessons approve LES-000123 --by vijendra
    python -m app.learning.lessons reject LES-000123 --by vijendra --note "..."
"""

import argparse
import hashlib
import sys
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.governance import service
from app.governance.enums import EpistemicStatus, LifecycleStatus, RecordType, RelationType
from app.governance.models import Record, RecordRelation
from app.governance.schemas import RecordCreate, RelationCreate, TransitionRequest
from app.retrieval.embeddings import Embedder
from app.retrieval.models import RecordEmbedding

ACTOR = "lesson-drafter"
LESSON_WORTHY = {"reusable_lesson"}


class LessonError(Exception):
    pass


@dataclass
class DraftResult:
    drafted: list[str] = field(default_factory=list)   # new lesson refs
    skipped: list[str] = field(default_factory=list)   # error refs that already have a lesson / are not lesson-worthy


def _golden_questions() -> dict[str, str]:
    from app.evaluation.dataset import load_golden_set
    tasks, _, _ = load_golden_set()
    return {t.id: t.question for t in tasks}


def example_questions(error: Record) -> list[str]:
    """Questions where this mistake happened (golden-set occurrences and user reports)."""
    golden = _golden_questions()
    questions = []
    for occ in error.content.get("occurrences", []):
        task_id = occ.rsplit(":", 1)[-1]
        if task_id in golden:
            questions.append(golden[task_id])
    if not questions and error.content.get("question"):
        questions.append(error.content["question"])
    return list(dict.fromkeys(questions))


def lesson_embedding_text(content: dict) -> str:
    examples = " | ".join(content.get("example_questions", []))
    return f"{content.get('applies_when', '')}\n{content['lesson']}\nExample questions: {examples}"


def _has_lesson(session: Session, error: Record) -> bool:
    return session.execute(select(RecordRelation).where(
        RecordRelation.target_id == error.record_id,
        RecordRelation.relation_type == RelationType.DERIVED_FROM.value,
    )).first() is not None


def draft_lessons(session: Session, embedder: Embedder, project_id: str = "quillmere") -> DraftResult:
    result = DraftResult()
    errors = session.execute(select(Record).where(
        Record.project_id == project_id,
        Record.record_type == RecordType.ERROR.value,
        Record.lifecycle_status == LifecycleStatus.VALIDATED.value,
    ).order_by(Record.ref)).scalars().all()

    for error in errors:
        c = error.content
        if c.get("suggested_lesson_class") not in LESSON_WORTHY or not c.get("preventive_action") \
                or _has_lesson(session, error):
            result.skipped.append(error.ref)
            continue

        content = {
            "lesson": c["preventive_action"],
            "lesson_class": "reusable_lesson",
            "evidence_count": c.get("recurrence_count", 1),
            "applies_when": c.get("description"),
            "error_category": c.get("error_category"),
            "source_errors": [error.ref],
            "example_questions": example_questions(error),
        }
        lesson = service.create_record(session, RecordCreate(
            record_type=RecordType.LESSON,
            title=f"Lesson ({c.get('error_category')}): {c['preventive_action']}"[:300],
            summary=c.get("description") or c["preventive_action"],
            source="error-memory",
            source_reference=error.ref,
            epistemic_status=EpistemicStatus.ASSUMPTION,  # believed helpful; proven only by measurement
            confidence_score=0.6,
            content=content,
            category=c.get("error_category"),
            project_id=project_id,
            tags=["lesson", c.get("error_category") or "other"],
            actor=ACTOR,
            reason=f"Drafted from validated error {error.ref}",
        ))
        service.transition_record(session, lesson.record_id, TransitionRequest(
            target_status=LifecycleStatus.VALIDATED, actor=ACTOR,
            reason="Text taken from a human-validated preventive action; awaiting approval"))
        for relation in (RelationType.DERIVED_FROM, RelationType.PREVENTS):
            service.relate_records(session, lesson.record_id, RelationCreate(
                target_id=error.record_id, relation_type=relation, actor=ACTOR))

        text = lesson_embedding_text(content)
        vector = embedder.embed([text])[0]
        with service._transaction(session):
            session.add(RecordEmbedding(record_id=lesson.record_id, record_version=lesson.version,
                                        model=embedder.model, embedding=vector,
                                        content_hash=hashlib.sha256(text.encode()).hexdigest()))
        result.drafted.append(lesson.ref)
    return result


def get_lesson(session: Session, ref: str) -> Record:
    rec = session.execute(select(Record).where(Record.ref == ref.upper())).scalar_one_or_none()
    if rec is None or rec.record_type != RecordType.LESSON.value:
        raise LessonError(f"No lesson {ref}")
    return rec


def list_lessons(session: Session, status: str | None = "validated", project_id: str = "quillmere") -> list[Record]:
    query = select(Record).where(Record.record_type == RecordType.LESSON.value, Record.project_id == project_id)
    if status:
        query = query.where(Record.lifecycle_status == status)
    return list(session.execute(query.order_by(Record.ref)).scalars())


def approve(session: Session, ref: str, by: str, note: str | None = None) -> Record:
    rec = get_lesson(session, ref)
    if rec.lifecycle_status not in (LifecycleStatus.VALIDATED.value, LifecycleStatus.UNDER_REVIEW.value):
        raise LessonError(f"{ref} is {rec.lifecycle_status}; only validated or under-review lessons can be approved")
    return service.transition_record(session, rec.record_id, TransitionRequest(
        target_status=LifecycleStatus.ACTIVE, actor=by, approved_by=by,
        reason=note or "Lesson approved for use in the pre-flight check"))


def reject(session: Session, ref: str, by: str, note: str) -> Record:
    rec = get_lesson(session, ref)
    return service.transition_record(session, rec.record_id, TransitionRequest(
        target_status=LifecycleStatus.ARCHIVED, actor=by, reason=f"Lesson rejected: {note}"))


def _print(rec: Record, full: bool = False) -> None:
    c = rec.content
    print(f"\n{rec.ref} [{rec.lifecycle_status}] {c.get('error_category')}  evidence x{c.get('evidence_count')}"
          f"  from {', '.join(c.get('source_errors', []))}  used {rec.usage_count}x")
    print(f"  Applies when: {c.get('applies_when')}")
    print(f"  Lesson:       {c.get('lesson')}")
    if full:
        for q in c.get("example_questions", []):
            print(f"  Example:      {q}")


def main(argv=None, embedder=None) -> None:
    from app.db import SessionLocal

    parser = argparse.ArgumentParser(description="Draft and approve lessons.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("draft")
    p = sub.add_parser("list")
    p.add_argument("--status", default="validated", help="validated (default), active, under_review, archived or all")
    p = sub.add_parser("show")
    p.add_argument("ref")
    for name in ("approve", "reject"):
        p = sub.add_parser(name)
        p.add_argument("ref")
        p.add_argument("--by", required=True)
        p.add_argument("--note", required=(name == "reject"))
    args = parser.parse_args(argv)

    with SessionLocal() as session:
        try:
            if args.command == "draft":
                if embedder is None:
                    from app.retrieval.embeddings import OpenAIEmbedder
                    embedder = OpenAIEmbedder()
                result = draft_lessons(session, embedder)
                print(f"Drafted {len(result.drafted)} lesson(s): {result.drafted}")
                print(f"Skipped {len(result.skipped)} error(s) (already have a lesson, or not lesson-worthy): "
                      f"{result.skipped}")
                print("Review them with:  python -m app.learning.lessons list")
            elif args.command == "list":
                rows = list_lessons(session, None if args.status == "all" else args.status)
                for rec in rows:
                    _print(rec)
                print(f"\n{len(rows)} lesson(s).")
            elif args.command == "show":
                _print(get_lesson(session, args.ref), full=True)
            elif args.command == "approve":
                print(f"Approved {approve(session, args.ref, args.by, args.note).ref}: now used in pre-flight checks.")
            elif args.command == "reject":
                print(f"Rejected {reject(session, args.ref, args.by, args.note).ref} (archived).")
        except (LessonError, service.GovernanceError) as exc:
            sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
