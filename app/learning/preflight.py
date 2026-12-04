"""Pre-flight check: before answering, find active lessons relevant to the task.

Only lessons above a similarity threshold are used (at most a few), so a VAT lesson does not
appear in a sick-leave question. Usage is counted on each lesson used.
"""

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.governance.enums import LifecycleStatus, RecordType
from app.governance.models import Record
from app.retrieval.embeddings import Embedder
from app.retrieval.search import hybrid_search

DEFAULT_MIN_SIMILARITY = 0.30
DEFAULT_MAX_LESSONS = 3


@dataclass
class LessonHit:
    record_id: object
    ref: str
    category: str | None
    lesson: str
    similarity: float


def relevant_lessons(session: Session, task: str, embedder: Embedder, *, project_id: str | None = None,
                     max_lessons: int = DEFAULT_MAX_LESSONS, min_similarity: float = DEFAULT_MIN_SIMILARITY,
                     query_vec: list[float] | None = None, track_usage: bool = True) -> list[LessonHit]:
    hits = hybrid_search(session, task, embedder, k=max_lessons * 3, project_id=project_id,
                         record_types=[RecordType.LESSON.value], statuses=[LifecycleStatus.ACTIVE.value],
                         query_vec=query_vec)
    chosen = []
    for h in hits:
        if h.similarity is None or h.similarity < min_similarity:
            continue  # keyword-only or weak matches are not trusted for behaviour-changing lessons
        rec = session.get(Record, h.record_id)
        chosen.append(LessonHit(record_id=h.record_id, ref=h.ref, category=rec.content.get("error_category"),
                                lesson=rec.content["lesson"], similarity=h.similarity))
        if len(chosen) == max_lessons:
            break

    if track_usage and chosen:
        # Usage counters are telemetry, not knowledge: updated directly, without a new version.
        session.execute(text(
            "UPDATE records SET usage_count = usage_count + 1, last_accessed = now() WHERE record_id = ANY(:ids)"
        ), {"ids": [h.record_id for h in chosen]})
        session.commit()
    return chosen


def format_lessons(lessons: list[LessonHit]) -> str:
    return "\n".join(f"- [{h.ref}] {h.lesson}" for h in lessons)
