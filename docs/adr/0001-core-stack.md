# ADR 0001: Core stack

Date: 2026-12-03
Status: Accepted

## Context
The system must be auditable, transactional and testable. Records and their
embeddings must stay consistent, and every write must be versioned.

## Decision
- Python + FastAPI for the API, built as a modular monolith (one module per engine).
- PostgreSQL 16 with pgvector for records, versions, audit log and embeddings in one database.
- Alembic for schema migrations, pytest for tests.
- OpenAI for chat and embeddings.
- n8n is not used for core logic. It may be added later at the edges
  (ingestion triggers, approval notifications) calling the API.

## Consequences
- One database keeps a record and its embedding in the same transaction.
- No separate vector DB or graph DB until data shows they are needed.
- Splitting modules into services is possible later because boundaries exist from day one.
