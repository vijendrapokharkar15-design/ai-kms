"""Hybrid search: vector similarity + keyword (full-text) search, merged by reciprocal rank fusion.

Only ACTIVE records are searchable, so superseded, archived and deleted knowledge never
reaches an agent.
"""

import re
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.governance.enums import AccessLevel, LifecycleStatus, RecordType
from app.governance.models import Record
from app.retrieval.embeddings import Embedder
from app.retrieval.models import RecordEmbedding

RRF_K = 60  # standard constant for reciprocal rank fusion
_TOKEN = re.compile(r"[a-z0-9]+")


@dataclass
class SearchHit:
    record_id: object
    ref: str
    title: str
    body: str
    document: str | None
    section: str | None
    effective_date: str | None
    score: float
    vector_rank: int | None = None
    keyword_rank: int | None = None
    similarity: float | None = None
    signals: list[str] = field(default_factory=list)


def _keyword_query(query: str) -> str:
    """OR together the query words so partial matches still rank (to_tsquery drops stop words)."""
    words = sorted(set(_TOKEN.findall(query.lower())))
    return " | ".join(words)


def _filters(project_id: str | None, access_levels: list[str], record_types: list[str],
             statuses: list[str] | None = None):
    conds = [Record.lifecycle_status.in_(statuses or [LifecycleStatus.ACTIVE.value]),
             Record.record_type.in_(record_types),
             Record.access_level.in_(access_levels),
             (Record.expiry_date.is_(None)) | (Record.expiry_date >= date.today())]
    if project_id:
        conds.append(Record.project_id == project_id)
    return conds


def vector_search(session: Session, query_vec: list[float], k: int, project_id: str | None,
                  access_levels: list[str], record_types: list[str],
                  statuses: list[str] | None = None) -> list[tuple[Record, float]]:
    distance = RecordEmbedding.embedding.cosine_distance(query_vec)
    rows = session.execute(
        select(Record, distance.label("distance"))
        .join(RecordEmbedding, RecordEmbedding.record_id == Record.record_id)
        .where(*_filters(project_id, access_levels, record_types, statuses))
        .order_by(distance)
        .limit(k)
    ).all()
    return [(rec, 1 - dist) for rec, dist in rows]


def keyword_search(session: Session, query: str, k: int, project_id: str | None,
                   access_levels: list[str], record_types: list[str],
                   statuses: list[str] | None = None) -> list[Record]:
    tsq = _keyword_query(query)
    if not tsq:
        return []
    ranked = session.execute(text("""
        SELECT record_id, ts_rank_cd(search_tsv, to_tsquery('english', :q)) AS rank
        FROM records
        WHERE search_tsv @@ to_tsquery('english', :q)
        ORDER BY rank DESC
        LIMIT :k
    """), {"q": tsq, "k": k * 3}).all()
    if not ranked:
        return []
    ids = [row.record_id for row in ranked]
    allowed = {r.record_id: r for r in session.execute(
        select(Record).where(Record.record_id.in_(ids),
                             *_filters(project_id, access_levels, record_types, statuses))).scalars()}
    return [allowed[i] for i in ids if i in allowed][:k]


def hybrid_search(session: Session, query: str, embedder: Embedder, k: int = 8, candidates: int = 20,
                  project_id: str | None = None, access_levels: list[str] | None = None,
                  record_types: list[str] | None = None, statuses: list[str] | None = None,
                  query_vec: list[float] | None = None) -> list[SearchHit]:
    """Defaults: active KNOWLEDGE records only. Errors and lessons are searched separately."""
    access_levels = access_levels or [AccessLevel.PUBLIC.value, AccessLevel.INTERNAL.value]
    record_types = record_types or [RecordType.KNOWLEDGE.value]
    query_vec = query_vec or embedder.embed([query])[0]
    vec = vector_search(session, query_vec, candidates, project_id, access_levels, record_types, statuses)
    kw = keyword_search(session, query, candidates, project_id, access_levels, record_types, statuses)

    hits: dict = {}

    def hit_for(rec: Record) -> SearchHit:
        if rec.record_id not in hits:
            c = rec.content or {}
            hits[rec.record_id] = SearchHit(
                record_id=rec.record_id, ref=rec.ref, title=rec.title, body=c.get("body", rec.summary),
                document=c.get("document"), section=c.get("section"), effective_date=c.get("effective_date"),
                score=0.0)
        return hits[rec.record_id]

    for rank, (rec, sim) in enumerate(vec, 1):
        h = hit_for(rec)
        h.vector_rank, h.similarity = rank, round(float(sim), 4)
        h.score += 1 / (RRF_K + rank)
        h.signals.append("vector")
    for rank, rec in enumerate(kw, 1):
        h = hit_for(rec)
        h.keyword_rank = rank
        h.score += 1 / (RRF_K + rank)
        h.signals.append("keyword")

    ranked = sorted(hits.values(), key=lambda h: (-h.score, -(h.similarity or 0)))
    return ranked[:k]
