# ADR 0004: Section-level ingestion, hybrid retrieval and human-approved supersession

Date: 2026-12-04
Status: Accepted

## Context
The naive agent receives the whole handbook (about 3,700 tokens) and still answers from
outdated documents. Stage 2 must cut tokens and stop outdated knowledge reaching the agent.

## Decision
- Each handbook section (a `##` heading) becomes one knowledge record, created through the
  governance gate. Re-ingestion is idempotent via a SHA-256 content hash.
- Embeddings (text-embedding-3-small, pgvector HNSW) are derived index data: stored in
  `record_embeddings`, rebuilt on change, not versioned.
- Retrieval is hybrid: vector similarity + Postgres full-text, merged by reciprocal rank fusion.
  Only `active` records are searchable.
- Conflicts are detected automatically (explicit "replaces X" statements, or high similarity with
  changed numbers), confirmed by a cheap LLM check, and queued as review items. A record is only
  marked superseded when a human approves (`link_supersession`, approval required).
- The context builder packs ranked sections into a token budget (default 1,500) and saves a
  `context_snapshot` record for every package, for traceability.

## Consequences
- Outdated sections disappear from retrieval without deleting history.
- Partial replacement works: only the replaced sections of a document are superseded.
- The human review step adds a manual task after ingestion, by design.
- Retrieval quality is measured separately (primary source hit rate, source recall), so retrieval
  misses can be told apart from reasoning errors.
