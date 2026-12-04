"""Ingests handbook sections as governed knowledge records, with embeddings.

Every record change goes through the governance gate. Re-running is idempotent:
unchanged sections are skipped, changed sections get a new version (never a duplicate).
"""

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.governance import service
from app.governance.enums import EpistemicStatus, LifecycleStatus, RecordType
from app.governance.lifecycle import FROZEN_STATES
from app.governance.models import Record
from app.governance.schemas import RecordCreate, RecordUpdate, TransitionRequest
from app.ingestion.parser import Section, parse_folder
from app.retrieval.embeddings import Embedder
from app.retrieval.models import RecordEmbedding

ACTOR = "ingestion-pipeline"
DEFAULT_PROJECT = "quillmere"
DEFAULT_SOURCE = "quillmere-handbook"


@dataclass
class IngestStats:
    created: list[str] = field(default_factory=list)   # refs
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    embedded: int = 0
    record_ids: list = field(default_factory=list)      # every record touched or confirmed this run


def _summary(body: str, limit: int = 240) -> str:
    first = body.split("\n\n")[0].replace("\n", " ").strip()
    return first if len(first) <= limit else first[: limit - 3].rstrip() + "..."


def _content(section: Section) -> dict:
    return {
        "body": section.body,
        "document": section.document,
        "document_title": section.document_title,
        "section": section.section,
        "effective_date": section.effective_date.isoformat() if section.effective_date else None,
        "content_hash": section.content_hash,
    }


def _find_existing(session: Session, section: Section, project_id: str) -> Record | None:
    return session.execute(
        select(Record).where(
            Record.source_reference == section.source_reference,
            Record.project_id == project_id,
            Record.lifecycle_status != LifecycleStatus.DELETED.value,
        ).order_by(Record.created_at.desc())
    ).scalars().first()


def _activate(session: Session, record: Record) -> Record:
    for target, reason in ((LifecycleStatus.VALIDATED, "Ingested from trusted handbook source"),
                           (LifecycleStatus.ACTIVE, "Handbook section available for retrieval")):
        record = service.transition_record(session, record.record_id, TransitionRequest(
            target_status=target, actor=ACTOR, reason=reason))
    return record


def _store_embedding(session: Session, record: Record, section: Section, vector: list[float], model: str) -> None:
    with service._transaction(session):
        row = session.get(RecordEmbedding, record.record_id)
        if row is None:
            row = RecordEmbedding(record_id=record.record_id)
            session.add(row)
        row.record_version = record.version
        row.model = model
        row.content_hash = section.content_hash
        row.embedding = vector


def ingest_sections(session: Session, sections: list[Section], embedder: Embedder,
                    project_id: str = DEFAULT_PROJECT, source: str = DEFAULT_SOURCE) -> IngestStats:
    stats = IngestStats()
    to_embed: list[tuple[Record, Section]] = []

    for section in sections:
        existing = _find_existing(session, section, project_id)
        changed = existing is not None and existing.content.get("content_hash") != section.content_hash
        frozen = existing is not None and LifecycleStatus(existing.lifecycle_status) in FROZEN_STATES

        if existing is None or (changed and frozen):
            record = service.create_record(session, RecordCreate(
                record_type=RecordType.KNOWLEDGE,
                title=f"{section.document_title} - {section.section}",
                summary=_summary(section.body),
                source=source,
                source_reference=section.source_reference,
                epistemic_status=EpistemicStatus.VERIFIED_FACT,
                confidence_score=0.9,
                content=_content(section),
                category=section.area,
                project_id=project_id,
                tags=[section.area, "handbook"],
                actor=ACTOR,
                reason=f"Ingested from {section.document}",
            ))
            record = _activate(session, record)
            stats.created.append(record.ref)
            to_embed.append((record, section))

        elif changed:
            record = service.update_record(session, existing.record_id, RecordUpdate(
                actor=ACTOR,
                reason=f"Source document {section.document} changed",
                summary=_summary(section.body),
                content=_content(section),
            ))
            stats.updated.append(record.ref)
            to_embed.append((record, section))

        else:
            record = existing
            stats.unchanged.append(record.ref)
            emb = session.get(RecordEmbedding, record.record_id)
            if not frozen and (emb is None or emb.content_hash != section.content_hash):
                to_embed.append((record, section))

        stats.record_ids.append(record.record_id)

    if to_embed:
        vectors = embedder.embed([s.embedding_text for _, s in to_embed])
        for (record, section), vector in zip(to_embed, vectors):
            _store_embedding(session, record, section, vector, embedder.model)
        stats.embedded = len(to_embed)
    return stats


def ingest_folder(session: Session, folder: Path, embedder: Embedder, **kwargs) -> IngestStats:
    return ingest_sections(session, parse_folder(folder), embedder, **kwargs)
