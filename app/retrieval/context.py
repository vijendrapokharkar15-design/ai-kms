"""The context builder: turns a task into a small, ranked, token-budgeted context package.

Every package can be saved as a context_snapshot record, so for any answer you can see
exactly which knowledge the agent was given.
"""

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.governance import service
from app.governance.enums import EpistemicStatus, RecordType
from app.governance.schemas import RecordCreate
from app.retrieval.embeddings import Embedder
from app.retrieval.search import SearchHit, hybrid_search
from app.retrieval.tokens import count_tokens

DEFAULT_BUDGET = 1500


@dataclass
class ContextPackage:
    task: str
    text: str
    hits: list[SearchHit]
    tokens: int
    budget: int
    dropped: list[str] = field(default_factory=list)  # refs that did not fit the budget
    snapshot_ref: str | None = None

    @property
    def record_ids(self) -> list[str]:
        return [str(h.record_id) for h in self.hits]

    @property
    def refs(self) -> list[str]:
        return [h.ref for h in self.hits]

    @property
    def documents(self) -> list[str]:
        return sorted({h.document for h in self.hits if h.document})


def format_hit(hit: SearchHit) -> str:
    where = " > ".join(p for p in (hit.title,) if p)
    effective = f" (effective {hit.effective_date})" if hit.effective_date else ""
    return f"### [{hit.ref}] {where}{effective}\n{hit.body}"


def build_context(session: Session, task: str, embedder: Embedder, *, budget: int = DEFAULT_BUDGET,
                  top_k: int = 8, project_id: str | None = None, save_snapshot: bool = True,
                  actor: str = "context-builder", query_vec: list[float] | None = None,
                  lesson_refs: list[str] | None = None) -> ContextPackage:
    ranked = hybrid_search(session, task, embedder, k=top_k, project_id=project_id, query_vec=query_vec)

    chosen: list[SearchHit] = []
    blocks: list[str] = []
    used = 0
    dropped = []
    seen_bodies = set()
    for hit in ranked:
        if hit.body in seen_bodies:  # identical text from two records: keep one
            continue
        block = format_hit(hit)
        cost = count_tokens(block) + 2
        if used + cost > budget:
            dropped.append(hit.ref)
            continue  # a smaller, lower-ranked section may still fit
        chosen.append(hit)
        blocks.append(block)
        used += cost
        seen_bodies.add(hit.body)

    package = ContextPackage(task=task, text="\n\n".join(blocks), hits=chosen, tokens=used,
                             budget=budget, dropped=dropped)

    if save_snapshot:
        snap = service.create_record(session, RecordCreate(
            record_type=RecordType.CONTEXT_SNAPSHOT,
            title=f"Context for: {task[:120]}",
            summary=f"{len(chosen)} sections, {used} tokens (budget {budget})",
            source="context-builder",
            epistemic_status=EpistemicStatus.TEMPORARY_CONTEXT,
            confidence_score=1.0,
            content={"task": task, "record_ids_used": package.record_ids, "token_count": used,
                     "lesson_refs_used": lesson_refs or []},
            project_id=project_id,
            actor=actor,
        ))
        package.snapshot_ref = snap.ref
    return package
