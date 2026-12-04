"""Data functions behind the demo pages. No Streamlit imports here, so everything is testable.

The demo is read-only towards knowledge: it never approves, rejects, edits or deletes records.
Live answers may append context snapshots and lesson usage counts, exactly as the agents do.
"""

import json
import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from app.evaluation.dataset import RESULTS_DIR, load_golden_set, resolve_task_set

STAGES = [  # (agent, display name)
    ("naive", "Naive: whole handbook"),
    ("rag", "Stage 2: retrieval"),
    ("learning", "Stage 3: + lessons"),
    ("tools", "+ arithmetic tools"),
]
STAGE_NAMES = dict(STAGES)


def results_dir() -> Path:
    return Path(os.environ.get("DEMO_RESULTS_DIR", RESULTS_DIR))


# ---------- evaluation runs ----------

@dataclass
class Run:
    folder: str
    agent: str
    task_set: str
    started_at: str
    judge_version: str
    tools_version: str | None
    summary: dict
    meta: dict

    @property
    def stage(self) -> str:
        return STAGE_NAMES.get(self.agent, self.agent)


def list_runs() -> list[Run]:
    runs = []
    for path in sorted(results_dir().glob("*/results.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        meta = data.get("meta", {})
        if meta.get("partial_run"):
            continue
        runs.append(Run(folder=path.parent.name, agent=meta.get("agent", "naive"),
                        task_set=meta.get("golden_set_name", "golden"), started_at=meta.get("started_at", ""),
                        judge_version=meta.get("judge_version", "v1"), tools_version=meta.get("tools_version"),
                        summary=data.get("summary", {}), meta=meta))
    return runs


def load_results(folder: str) -> list[dict]:
    data = json.loads((results_dir() / folder / "results.json").read_text(encoding="utf-8"))
    return data["results"]


def journey(task_set: str) -> list[Run]:
    """One run per stage: the latest full run graded with the current judge (v2).

    A run that was re-scored keeps its original start time, so the re-scored copy wins by
    being the one with judge v2. For tools, the latest tools version wins.
    """
    best: dict[str, Run] = {}
    for run in list_runs():
        if run.task_set != task_set or run.judge_version != "v2":
            continue
        current = best.get(run.agent)
        key = (run.tools_version or "", run.started_at, run.folder)
        if current is None or key > (current.tools_version or "", current.started_at, current.folder):
            best[run.agent] = run
    return [best[agent] for agent, _ in STAGES if agent in best]


def journey_table() -> list[dict]:
    """Rows for the journey charts: one per stage, golden and holdout side by side."""
    golden = {r.agent: r for r in journey("golden")}
    holdout = {r.agent: r for r in journey("holdout")}
    rows = []
    for agent, name in STAGES:
        g, h = golden.get(agent), holdout.get(agent)
        if not g and not h:
            continue
        rows.append({
            "stage": name,
            "golden_accuracy": g.summary.get("accuracy_pct") if g else None,
            "holdout_accuracy": h.summary.get("accuracy_pct") if h else None,
            "golden_tokens": g.summary.get("avg_input_tokens") if g else None,
            # VAT & threshold questions: comparable across all stages (every run has trap-type accuracy)
            "golden_vat": g.summary.get("by_trap_type", {}).get("vat_units", {}).get("accuracy_pct") if g else None,
            "holdout_vat": h.summary.get("by_trap_type", {}).get("vat_units", {}).get("accuracy_pct") if h else None,
            "golden_run": g.folder if g else None,
            "holdout_run": h.folder if h else None,
        })
    return rows


def trap_table(task_set: str) -> dict[str, dict[str, float]]:
    """{stage: {trap type: accuracy %}} for the journey runs of one task set."""
    return {run.stage: {trap: b["accuracy_pct"] for trap, b in run.summary.get("by_trap_type", {}).items()}
            for run in journey(task_set)}


def task_matrix(task_set: str) -> list[dict]:
    """Per task, the run-by-run labels at each stage, e.g. {'task': 'H01', 'Stage 2': 'iii', ...}."""
    rows: dict[str, dict] = defaultdict(dict)
    for run in journey(task_set):
        for r in load_results(run.folder):
            rows[r["task_id"]].setdefault("task", r["task_id"])
            rows[r["task_id"]].setdefault("trap", r["trap_type"])
            rows[r["task_id"]][run.stage] = rows[r["task_id"]].get(run.stage, "") + r["label"][0]
    return [rows[k] for k in sorted(rows)]


# ---------- questions and replayed answers ----------

def questions(task_set: str) -> list[dict]:
    tasks, _, _ = load_golden_set(resolve_task_set(task_set)[1])
    return [{"id": t.id, "question": t.question, "expected": t.expected_answer, "trap": t.trap_type}
            for t in tasks]


def replay(task_set: str, task_id: str, agent: str, run_no: int = 1) -> dict | None:
    """A saved answer from the journey run of this agent (no API call)."""
    run = next((r for r in journey(task_set) if r.agent == agent), None)
    if run is None:
        return None
    rows = [r for r in load_results(run.folder) if r["task_id"] == task_id]
    if not rows:
        return None
    row = next((r for r in rows if r["run"] == run_no), rows[0])
    return {"run_folder": run.folder, "runs": "".join(r["label"][0] for r in sorted(rows, key=lambda x: x["run"])),
            **row}


# ---------- live answers ----------

LIVE_ACTOR = "demo-live"  # every live demo answer is saved under this actor, which the daily cap counts


def build_agent(agent: str, client=None, embedder=None, save_snapshots: bool = True):
    from app.config import get_settings
    from app.db import SessionLocal
    from app.evaluation.dataset import load_corpus
    from app.evaluation.naive_agent import NaiveAgent
    from app.evaluation.rag_agent import RagAgent

    settings = get_settings()
    if client is None:
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
    if agent == "naive":
        return NaiveAgent(client, load_corpus(), model=settings.openai_chat_model)
    if embedder is None:
        from app.retrieval.embeddings import OpenAIEmbedder
        embedder = OpenAIEmbedder(client)
    return RagAgent(client, embedder, SessionLocal, model=settings.openai_chat_model,
                    use_lessons=agent in ("learning", "tools"), use_tools=agent == "tools",
                    save_snapshots=save_snapshots, actor=LIVE_ACTOR)


def live_answer(question: str, agent: str, client=None, embedder=None, save_snapshots: bool = True) -> dict:
    from app.evaluation.pricing import cost_usd

    a = build_agent(agent, client, embedder, save_snapshots)
    got = a.answer(question)
    if agent == "naive" and save_snapshots:
        got.snapshot_ref = _naive_snapshot(question, got.input_tokens)
    return {"answer": got.answer, "input_tokens": got.input_tokens, "output_tokens": got.output_tokens,
            "latency_s": got.latency_s, "cost_usd": cost_usd(a.model, got.input_tokens, got.output_tokens),
            "retrieved": got.retrieved or [], "lessons": got.lessons or [], "tool_calls": got.tool_calls or [],
            "snapshot_ref": got.snapshot_ref, "retrieved_refs": got.retrieved_refs}


def _naive_snapshot(question: str, tokens: int) -> str:
    """The naive agent has no context builder; record its live use so it is traceable and counted."""
    from app.governance import service
    from app.governance.enums import EpistemicStatus, RecordType
    from app.governance.schemas import RecordCreate
    with _session() as session:
        rec = service.create_record(session, RecordCreate(
            record_type=RecordType.CONTEXT_SNAPSHOT, title=f"Context for: {question[:120]}",
            summary=f"Naive agent: whole handbook, {tokens} prompt tokens", source="demo",
            epistemic_status=EpistemicStatus.TEMPORARY_CONTEXT, confidence_score=1.0,
            content={"task": question, "record_ids_used": [], "token_count": tokens},
            project_id="quillmere", actor=LIVE_ACTOR))
        return rec.ref


def live_used_today() -> int:
    """Live answers given by the demo since midnight UTC (all visitors together)."""
    from datetime import datetime, timezone

    from sqlalchemy import func

    from app.governance.models import Record
    midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    with _session() as session:
        return session.execute(select(func.count()).select_from(Record).where(
            Record.record_type == "context_snapshot", Record.created_by == LIVE_ACTOR,
            Record.created_at >= midnight)).scalar_one()


def access_code_ok(entered: str | None) -> bool:
    """True when no DEMO_ACCESS_CODE is configured (local use) or the entered code matches."""
    import hmac
    expected = os.environ.get("DEMO_ACCESS_CODE", "")
    if not expected:
        return True
    return bool(entered) and hmac.compare_digest(entered.strip(), expected)


def daily_limit() -> int | None:
    value = os.environ.get("DEMO_DAILY_LIMIT", "").strip()
    return int(value) if value.isdigit() else None


def openai_configured() -> bool:
    from app.config import get_settings
    key = get_settings().openai_api_key
    return bool(key) and not key.startswith("sk-your")


def naive_reference_tokens() -> int | None:
    run = next((r for r in journey("golden") if r.agent == "naive"), None)
    return run.summary.get("avg_input_tokens") if run else None


# ---------- records, errors, lessons ----------

def _session():
    from app.db import SessionLocal
    return SessionLocal()


def record_by_ref(session, ref: str):
    from app.governance.models import Record
    return session.execute(select(Record).where(Record.ref == ref.strip().upper())).scalar_one_or_none()


def ref_for_source(source_reference: str, project_id: str = "quillmere") -> str | None:
    """e.g. 'it-device-policy.md#lost-devices' -> 'KN-000057'"""
    from app.governance.models import Record
    with _session() as session:
        rec = session.execute(select(Record).where(Record.source_reference == source_reference,
                                                   Record.project_id == project_id)
                              .order_by(Record.created_at)).scalars().first()
        return rec.ref if rec else None


def lessons_by_refs(session, refs: list[str]) -> list[dict]:
    from app.governance.models import Record
    if not refs:
        return []
    rows = session.execute(select(Record).where(Record.ref.in_(refs))).scalars().all()
    return [{"ref": r.ref, "category": r.content.get("error_category"), "lesson": r.content.get("lesson"),
             "status": r.lifecycle_status} for r in rows]


def errors_table(project_id: str = "quillmere") -> list[dict]:
    from app.learning.review import list_errors, seen_in
    with _session() as session:
        return [{"ref": e.ref, "status": e.lifecycle_status, "category": e.content.get("error_category"),
                 "recurrences": e.content.get("recurrence_count", 1),
                 "class": e.content.get("suggested_lesson_class"),
                 "resolution": e.content.get("resolution_status", "open"),
                 "seen_in": seen_in(e.content.get("occurrences", [])),
                 "root_cause": e.content.get("root_cause")}
                for e in list_errors(session, None, project_id)]


def lessons_table(project_id: str = "quillmere") -> list[dict]:
    from app.learning.lessons import list_lessons
    with _session() as session:
        return [{"ref": l.ref, "status": l.lifecycle_status, "category": l.content.get("error_category"),
                 "evidence": l.content.get("evidence_count"), "used": l.usage_count,
                 "from": ", ".join(l.content.get("source_errors", [])), "lesson": l.content.get("lesson")}
                for l in list_lessons(session, None, project_id)]


def _summarise_details(action: str, details: dict) -> str:
    if action == "transition":
        return f"{details.get('from')} -> {details.get('to')}"
    if action == "update":
        changes = details.get("changes", {})
        content = changes.get("content", {})
        if isinstance(content, dict) and "new" in content and isinstance(content["new"], dict):
            old, new = content.get("old") or {}, content["new"]
            changed = [k for k in new if (old or {}).get(k) != new.get(k)]
            return "changed " + ", ".join(changed or list(changes))
        return "changed " + ", ".join(changes)
    if action == "supersede":
        return f"superseded by {details.get('superseded_by')}"
    if action == "relate":
        return f"{details.get('relation_type')}"
    if action == "create":
        return f"created {details.get('ref', '')}"
    return ""


def story(ref: str) -> list[dict]:
    """The full audit trail of an error and every lesson derived from it, in time order."""
    from app.governance import service
    from app.governance.enums import RelationType
    from app.governance.models import Record, RecordRelation

    with _session() as session:
        error = record_by_ref(session, ref)
        if error is None:
            return []
        records = [error]
        lesson_ids = session.execute(select(RecordRelation.source_id).where(
            RecordRelation.target_id == error.record_id,
            RecordRelation.relation_type == RelationType.DERIVED_FROM.value)).scalars().all()
        records += [session.get(Record, i) for i in lesson_ids]
        events = []
        for rec in records:
            for a in service.list_audit(session, rec.record_id):
                events.append({"time": a.occurred_at.strftime("%Y-%m-%d %H:%M:%S"), "record": rec.ref,
                               "actor": a.actor, "action": a.action,
                               "what": _summarise_details(a.action, a.details or {}),
                               "approved_by": a.approved_by or "", "reason": a.reason or ""})
        return sorted(events, key=lambda e: e["time"])


def explore(ref: str) -> dict | None:
    """Control record, version history, audit trail and relations for any ref."""
    from app.governance import service
    from app.governance.models import Record

    with _session() as session:
        rec = record_by_ref(session, ref)
        if rec is None:
            return None

        def ref_of(record_id):
            other = session.get(Record, record_id)
            return other.ref if other else str(record_id)

        control = {k: (str(v) if v is not None and not isinstance(v, (str, int, float, list, dict, bool)) else v)
                   for k, v in ((c.name, getattr(rec, c.name)) for c in Record.__table__.columns)}
        return {
            "record": control,
            "versions": [{"version": v.version, "changed_by": v.changed_by, "reason": v.change_reason,
                          "at": v.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                          "status": v.snapshot.get("lifecycle_status"), "summary": v.snapshot.get("summary")}
                         for v in service.list_versions(session, rec.record_id)],
            "audit": [{"at": a.occurred_at.strftime("%Y-%m-%d %H:%M:%S"), "actor": a.actor, "action": a.action,
                       "what": _summarise_details(a.action, a.details or {}), "approved_by": a.approved_by or "",
                       "reason": a.reason or ""} for a in service.list_audit(session, rec.record_id)],
            "relations": [{"from": ref_of(r.source_id), "relation": r.relation_type, "to": ref_of(r.target_id),
                           "by": r.created_by} for r in service.list_relations(session, rec.record_id)],
        }


def conflict_reviews() -> list[dict]:
    from app.ingestion import review
    with _session() as session:
        out = []
        for item in review.list_items(session, None):
            d = review.describe(session, item)
            out.append({"id": d["review_id"], "status": d["status"], "older": d["older"]["ref"],
                        "older_title": d["older"]["title"], "newer": d["newer"]["ref"],
                        "newer_title": d["newer"]["title"], "decided_by": d["decided_by"] or "",
                        "note": d["decision_note"] or d["reason"] or ""})
        return out


def counts(project_id: str = "quillmere") -> dict[str, int]:
    from sqlalchemy import func

    from app.governance.models import AuditLog, Record
    with _session() as session:
        by_type = dict(session.execute(select(Record.record_type, func.count()).where(
            Record.project_id == project_id).group_by(Record.record_type)).all())
        audit = session.execute(select(func.count()).select_from(AuditLog)).scalar_one()
    return {**by_type, "audit_entries": audit}
