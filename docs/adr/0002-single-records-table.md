# ADR 0002: One records table with typed content, append-only history

Date: 2026-12-03
Status: Accepted

## Context
Five record types (knowledge, decision, error, lesson, context snapshot) all need
versioning, lifecycle states, audit, permissions and cross-type retrieval.

## Decision
- One `records` table holds the shared control fields. Type-specific fields live
  in a `content` JSONB column, validated by a Pydantic schema per type.
- `record_versions` stores a full snapshot at every version.
- `record_relations` holds typed links between records instead of a graph database.
- `audit_log` records every write.
- `record_versions` and `audit_log` are append-only, enforced by database triggers
  that block UPDATE, DELETE and TRUNCATE.
- All writes go through `app/governance/service.py`, one transaction per action.
- Rules, deletions and rollbacks need an `approved_by` value.

## Consequences
- One versioning, audit and lifecycle mechanism for every type.
- Type-specific fields are validated in code, not by column constraints.
- Rollback restores content as a new version: history only grows.
