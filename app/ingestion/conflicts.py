"""Finds sections that a newer section may have replaced, and queues them for human review.

Two signals produce candidate pairs (older section, newer section from a different document):
  1. explicit: the newer document says it replaces the older document by name
     ("This policy replaces the Password Policy ...")
  2. implicit: the two sections are very similar in meaning but state different numbers

A cheap LLM check then confirms each candidate. Confirmed pairs become review items.
Nothing is superseded until a human approves the review item.
"""

import json
import re
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.governance.enums import LifecycleStatus, RecordType
from app.governance.models import Record, ReviewItem
from app.retrieval.embeddings import cosine
from app.retrieval.models import RecordEmbedding

KIND = "supersede_candidate"
INTRO_SECTIONS = {"Scope"}
IMPLICIT_MIN_SIMILARITY = 0.75
EXPLICIT_MIN_SIMILARITY = 0.10  # low on purpose: the document names its predecessor, the LLM check filters

_NUMBER = re.compile(r"£?\d[\d,]*(?:\.\d+)?%?p?")

CHECK_PROMPT = """Two sections from a company handbook. The NEWER one took effect later.

OLDER section ({older_date}), from "{older_doc}":
{older_text}

NEWER section ({newer_date}), from "{newer_doc}":
{newer_text}

Does the NEWER section change or replace a rule in the OLDER section, so that the OLDER section
is now outdated? Answer "replaces": false if the newer section is about a different topic, or
says the older rule still applies or has not changed.

Reply with JSON only: {{"replaces": true | false, "reason": "<one sentence>"}}"""


@dataclass
class Candidate:
    older: Record
    newer: Record
    similarity: float
    signal: str  # "explicit" or "implicit"


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUMBER.findall(text)}


def _effective(record: Record) -> date | None:
    value = (record.content or {}).get("effective_date")
    return date.fromisoformat(value) if value else None


_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_REPLACE_WORDS = ("replace", "supersede")


def _mentions_document(newer_doc_text: str, older: Record) -> bool:
    """True if a sentence in the newer document says it replaces the older document by name,
    e.g. "This policy replaces the Password Policy". A plain mention does not count."""
    title = ((older.content or {}).get("document_title") or "").lower()
    if not title:
        return False
    for sentence in _SENTENCE.split(newer_doc_text.lower()):
        if title in sentence and any(word in sentence for word in _REPLACE_WORDS):
            return True
    return False


def find_candidates(session: Session, project_id: str) -> list[Candidate]:
    rows = session.execute(
        select(Record, RecordEmbedding.embedding)
        .join(RecordEmbedding, RecordEmbedding.record_id == Record.record_id)
        .where(Record.project_id == project_id,
               Record.record_type == RecordType.KNOWLEDGE.value,
               Record.lifecycle_status == LifecycleStatus.ACTIVE.value)
    ).all()
    records = [(rec, list(vec)) for rec, vec in rows]

    # Full text of each document, for spotting explicit "replaces X" statements.
    doc_text: dict[str, str] = {}
    for rec, _ in records:
        doc = rec.content.get("document", "")
        doc_text[doc] = doc_text.get(doc, "") + "\n" + rec.content.get("body", "")

    candidates = []
    for newer, newer_vec in records:
        if newer.content.get("section") in INTRO_SECTIONS:
            continue  # an intro says what changed; the actual replacement rule is in a later section
        newer_date = _effective(newer)
        newer_doc = newer.content.get("document")
        for older, older_vec in records:
            older_date = _effective(older)
            if (older.content.get("document") == newer_doc or not newer_date or not older_date
                    or older_date >= newer_date):
                continue
            sim = cosine(newer_vec, older_vec)
            explicit = _mentions_document(doc_text.get(newer_doc, ""), older)
            if explicit and sim >= EXPLICIT_MIN_SIMILARITY:
                candidates.append(Candidate(older, newer, sim, "explicit"))
            elif sim >= IMPLICIT_MIN_SIMILARITY:
                new_nums, old_nums = numbers(newer.content["body"]), numbers(older.content["body"])
                if new_nums and new_nums != old_nums:
                    candidates.append(Candidate(older, newer, sim, "implicit"))
    return candidates


class LLMConflictChecker:
    def __init__(self, client, model: str = "gpt-4o-mini"):
        self.client = client
        self.model = model

    def __call__(self, older: Record, newer: Record) -> tuple[bool, str]:
        prompt = CHECK_PROMPT.format(
            older_date=older.content.get("effective_date"), older_doc=older.content.get("document_title"),
            older_text=f"{older.content.get('section')}: {older.content.get('body')}",
            newer_date=newer.content.get("effective_date"), newer_doc=newer.content.get("document_title"),
            newer_text=f"{newer.content.get('section')}: {newer.content.get('body')}",
        )
        response = self.client.chat.completions.create(
            model=self.model, temperature=0, response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )
        try:
            data = json.loads(response.choices[0].message.content or "{}")
            return bool(data.get("replaces")), str(data.get("reason", ""))
        except json.JSONDecodeError:
            return False, "checker returned invalid JSON"


def detect_conflicts(session: Session, checker, project_id: str = "quillmere") -> list[ReviewItem]:
    """Creates pending review items for confirmed candidates. Safe to re-run: existing pairs are skipped."""
    created = []
    for cand in find_candidates(session, project_id):
        exists = session.execute(select(ReviewItem).where(
            ReviewItem.kind == KIND,
            ReviewItem.older_record_id == cand.older.record_id,
            ReviewItem.newer_record_id == cand.newer.record_id,
        )).scalar_one_or_none()
        if exists:
            continue
        replaces, reason = checker(cand.older, cand.newer)
        if not replaces:
            continue
        item = ReviewItem(kind=KIND, status="pending", older_record_id=cand.older.record_id,
                          newer_record_id=cand.newer.record_id, similarity=round(cand.similarity, 3),
                          signal=cand.signal, reason=reason)
        session.add(item)
        created.append(item)
    session.commit()
    return created
