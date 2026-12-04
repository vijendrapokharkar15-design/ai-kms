"""Error capture: turns mistakes into governed ERR records, merging repeats into recurring patterns.

Sources:
  - failed answers in an evaluation run (golden set only, never the holdout set)
  - a person reporting a wrong answer (POST /errors)

Each error gets a category, a pattern-level description and a proposed root cause from an LLM.
The root cause stays a hypothesis (status "captured") until a human validates it.
"""

import hashlib
import json
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.governance import service
from app.governance.enums import EpistemicStatus, LifecycleStatus, RecordType
from app.governance.models import Record
from app.governance.schemas import RecordCreate, RecordUpdate
from app.retrieval.embeddings import Embedder, cosine
from app.retrieval.models import RecordEmbedding

ACTOR = "error-capture"
DEDUP_MIN_SIMILARITY = 0.80
INACTIVE = (LifecycleStatus.ARCHIVED.value, LifecycleStatus.DELETED.value, LifecycleStatus.SUPERSEDED.value)

ERROR_CATEGORIES = {
    "threshold_boundary": "misreads 'up to and including' / 'more than' limits at or near the boundary",
    "vat_conversion": "fails to convert between VAT-inclusive and VAT-exclusive amounts before comparing",
    "numeric_comparison": "compares two numbers wrongly (e.g. says 450 is more than 500)",
    "missing_calculation": "states a rule but does not calculate the amount the question asks for",
    "date_arithmetic": "miscounts days or misapplies cut-off times and working days",
    "over_refusal": "says the handbook does not cover something that it does cover",
    "outdated_information": "uses an old or superseded rule",
    "multi_step_reasoning": "loses track across several reasoning steps",
    "question_ambiguity": "the question or reference answer is ambiguous; not really an agent error",
    "retrieval_miss": "the needed handbook section was not in the context",
    "other": "anything else",
}

CLASSIFY_PROMPT = """You are analysing a mistake made by an AI assistant that answers employee questions
from a company handbook.

Question: {question}
Correct answer: {expected}
Assistant's wrong answer: {answer}

Handbook sections the assistant was given:
{context}

Categories:
{categories}

Lesson classes:
- reusable_lesson: a general instruction would prevent this kind of mistake in future questions
- one_time_correction: a one-off slip unlikely to recur
- knowledge_gap: the handbook or the question itself is missing or ambiguous information
- model_limitation: the model cannot reliably do this even with guidance (e.g. arithmetic)
- process_failure: a pipeline problem, e.g. the right section was not retrieved

Describe the mistake as a GENERAL PATTERN (no question-specific numbers) so similar mistakes
can be grouped. Reply with JSON only:
{{"category": "<one category key>",
  "description": "<one sentence, general pattern>",
  "root_cause": "<one sentence: why the assistant made this mistake>",
  "corrective_action": "<the correct answer and how to reach it, for this question>",
  "preventive_action": "<one general instruction that would prevent this kind of mistake>",
  "suggested_lesson_class": "<one lesson class>"}}"""

LESSON_CLASSES = ("reusable_lesson", "one_time_correction", "knowledge_gap", "model_limitation",
                  "process_failure", "permanent_rule")


@dataclass
class Mistake:
    question: str
    wrong_answer: str
    expected_answer: str
    occurrence: str                 # unique key, e.g. "<run folder>:T28" or "report:<uuid>"
    context: str = ""
    source: str = "evaluation"
    failed_runs: int = 1


@dataclass
class Classification:
    category: str
    description: str
    root_cause: str
    corrective_action: str | None = None
    preventive_action: str | None = None
    suggested_lesson_class: str | None = None


@dataclass
class CaptureResult:
    created: list[str] = field(default_factory=list)      # refs of new error records
    merged: list[tuple[str, str]] = field(default_factory=list)  # (occurrence, existing ref)
    skipped: list[str] = field(default_factory=list)      # occurrences already captured
    lessons_flagged: list[str] = field(default_factory=list)  # active lessons that failed to prevent a recurrence


class LLMErrorClassifier:
    def __init__(self, client, model: str = "gpt-4o"):
        self.client = client
        self.model = model

    def __call__(self, mistake: Mistake) -> Classification:
        prompt = CLASSIFY_PROMPT.format(
            question=mistake.question, expected=mistake.expected_answer, answer=mistake.wrong_answer,
            context=mistake.context or "(not recorded)",
            categories="\n".join(f"- {k}: {v}" for k, v in ERROR_CATEGORIES.items()),
        )
        response = self.client.chat.completions.create(
            model=self.model, temperature=0, response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )
        try:
            data = json.loads(response.choices[0].message.content or "{}")
        except json.JSONDecodeError:
            data = {}
        return normalise(data)


def normalise(data: dict) -> Classification:
    category = str(data.get("category", "other")).strip().lower()
    lesson_class = str(data.get("suggested_lesson_class", "")).strip().lower() or None
    return Classification(
        category=category if category in ERROR_CATEGORIES else "other",
        description=str(data.get("description") or "Unclassified mistake").strip(),
        root_cause=str(data.get("root_cause") or "Unknown").strip(),
        corrective_action=data.get("corrective_action"),
        preventive_action=data.get("preventive_action"),
        suggested_lesson_class=lesson_class if lesson_class in LESSON_CLASSES else None,
    )


def dedup_text(category: str, description: str, root_cause: str) -> str:
    return f"{category}: {description} Root cause: {root_cause}"


def _already_captured(session: Session, occurrence: str, project_id: str) -> Record | None:
    return session.execute(select(Record).where(
        Record.project_id == project_id,
        Record.record_type == RecordType.ERROR.value,
        Record.content.contains({"occurrences": [occurrence]}),
    )).scalars().first()


def find_similar_error(session: Session, category: str, vector: list[float], project_id: str,
                       min_similarity: float = DEDUP_MIN_SIMILARITY) -> tuple[Record, float] | None:
    rows = session.execute(
        select(Record, RecordEmbedding.embedding)
        .join(RecordEmbedding, RecordEmbedding.record_id == Record.record_id)
        .where(Record.project_id == project_id,
               Record.record_type == RecordType.ERROR.value,
               Record.lifecycle_status.notin_(INACTIVE),
               Record.content["error_category"].astext == category)
    ).all()
    best = None
    for rec, vec in rows:
        sim = cosine(vector, list(vec))
        if sim >= min_similarity and (best is None or sim > best[1]):
            best = (rec, sim)
    return best


def task_id_of(occurrence: str) -> str | None:
    """'<run folder>:T28' -> 'T28'. User reports ('report:<uuid>') have no task."""
    prefix, _, task_id = occurrence.rpartition(":")
    return task_id if prefix and prefix != "report" else None


def find_error_for_task(session: Session, task_id: str, project_id: str) -> Record | None:
    """An open error that already covers this evaluation task (in any earlier run).

    A failure on the same task is a recurrence of that error, and keeps its human-validated
    category instead of a fresh LLM guess. Validated errors win over captured ones.
    """
    rows = session.execute(select(Record).where(
        Record.project_id == project_id,
        Record.record_type == RecordType.ERROR.value,
        Record.lifecycle_status.notin_(INACTIVE),
    )).scalars().all()
    matches = [r for r in rows if task_id in {task_id_of(o) for o in r.content.get("occurrences", [])}]
    if not matches:
        return None
    rank = {LifecycleStatus.VALIDATED.value: 0, LifecycleStatus.ACTIVE.value: 0}
    return sorted(matches, key=lambda r: (rank.get(r.lifecycle_status, 1),
                                          -r.content.get("recurrence_count", 1), r.ref))[0]


def _record_recurrence(session: Session, existing: Record, m: Mistake, actor: str, why: str,
                       result: CaptureResult) -> None:
    content = dict(existing.content)
    content["recurrence_count"] = content.get("recurrence_count", 1) + 1
    content["occurrences"] = [*content.get("occurrences", []), m.occurrence]
    service.update_record(session, existing.record_id, RecordUpdate(
        actor=actor, reason=f"Recurrence: {m.occurrence} ({why})", content=content))
    result.merged.append((m.occurrence, existing.ref))
    result.lessons_flagged.extend(_flag_lessons(session, existing, m.occurrence, actor))


def capture(session: Session, mistakes: list[Mistake], classifier, embedder: Embedder,
            project_id: str = "quillmere", actor: str = ACTOR) -> CaptureResult:
    result = CaptureResult()
    for m in mistakes:
        if _already_captured(session, m.occurrence, project_id):
            result.skipped.append(m.occurrence)
            continue

        # 1) Same task failed before: recurrence of that error. No LLM call, human category kept.
        task_id = task_id_of(m.occurrence)
        existing = find_error_for_task(session, task_id, project_id) if task_id else None
        if existing:
            _record_recurrence(session, existing, m, actor, f"same task {task_id}", result)
            continue

        # 2) New task: classify, then merge if it matches a known pattern.
        c = classifier(m)
        text = dedup_text(c.category, c.description, c.root_cause)
        vector = embedder.embed([text])[0]
        similar = find_similar_error(session, c.category, vector, project_id)

        if similar:
            existing, sim = similar
            _record_recurrence(session, existing, m, actor, f"similarity {sim:.2f}", result)
            continue

        record = service.create_record(session, RecordCreate(
            record_type=RecordType.ERROR,
            title=f"{c.category}: {c.description}"[:300],
            summary=c.description,
            source=m.source,
            source_reference=m.occurrence,
            epistemic_status=EpistemicStatus.ASSUMPTION,  # root cause is a hypothesis until validated
            confidence_score=0.5,
            content={
                "description": c.description,
                "error_category": c.category,
                "root_cause": c.root_cause,
                "corrective_action": c.corrective_action,
                "preventive_action": c.preventive_action,
                "related_task": m.question,
                "recurrence_count": 1,
                "resolution_status": "open",
                "occurrences": [m.occurrence],
                "question": m.question,
                "wrong_answer": m.wrong_answer,
                "expected_answer": m.expected_answer,
                "suggested_lesson_class": c.suggested_lesson_class,
            },
            category=c.category,
            project_id=project_id,
            tags=["error", c.category],
            actor=actor,
            reason=f"Captured from {m.source}: {m.occurrence}",
        ))
        with service._transaction(session):
            session.add(RecordEmbedding(record_id=record.record_id, record_version=record.version,
                                        model=embedder.model,
                                        content_hash=hashlib.sha256(text.encode()).hexdigest(),
                                        embedding=vector))
        result.created.append(record.ref)
    return result


def _flag_lessons(session: Session, error: Record, occurrence: str, actor: str) -> list[str]:
    """The mistake happened again although a lesson for it is active: send that lesson for review."""
    from app.governance.enums import RelationType
    from app.governance.models import RecordRelation
    from app.governance.schemas import TransitionRequest

    lesson_ids = session.execute(select(RecordRelation.source_id).where(
        RecordRelation.target_id == error.record_id,
        RecordRelation.relation_type == RelationType.DERIVED_FROM.value)).scalars().all()
    flagged = []
    for lesson_id in lesson_ids:
        lesson = session.get(Record, lesson_id)
        if lesson.lifecycle_status == LifecycleStatus.ACTIVE.value:
            service.transition_record(session, lesson_id, TransitionRequest(
                target_status=LifecycleStatus.UNDER_REVIEW, actor=actor,
                reason=f"Mistake {error.ref} recurred despite this lesson: {occurrence}"))
            flagged.append(lesson.ref)
    return flagged


# ---------- from evaluation results ----------

class HoldoutGuardError(Exception):
    pass


def mistakes_from_results(data: dict, run_folder: str, session: Session | None = None,
                          min_failed_runs: int | None = None) -> list[Mistake]:
    """One Mistake per task that failed in at least `min_failed_runs` runs (default: a majority)."""
    meta = data["meta"]
    if meta.get("golden_set_name", "golden") != "golden":
        raise HoldoutGuardError(
            f"Results are from the '{meta.get('golden_set_name')}' set. Only golden-set results may be "
            "used for learning; the holdout set must stay unseen.")
    runs = meta.get("runs", 1)
    threshold = min_failed_runs or (runs // 2 + 1)

    by_task: dict[str, list[dict]] = {}
    for row in data["results"]:
        by_task.setdefault(row["task_id"], []).append(row)

    mistakes = []
    for task_id, rows in sorted(by_task.items()):
        failed = [r for r in rows if r["label"] != "correct"]
        if len(failed) < threshold:
            continue
        example = failed[0]
        mistakes.append(Mistake(
            question=example["question"], wrong_answer=example["answer"],
            expected_answer=example["expected_answer"], occurrence=f"{run_folder}:{task_id}",
            context=_context_text(session, example.get("retrieved_refs") or []),
            source="evaluation", failed_runs=len(failed),
        ))
    return mistakes


def _context_text(session: Session | None, refs: list[str]) -> str:
    if not session or not refs:
        return ""
    records = session.execute(select(Record).where(Record.ref.in_(refs))).scalars().all()
    order = {ref: i for i, ref in enumerate(refs)}
    return "\n\n".join(f"[{r.ref}] {r.title}\n{r.content.get('body', '')}"
                       for r in sorted(records, key=lambda r: order.get(r.ref, 99)))
