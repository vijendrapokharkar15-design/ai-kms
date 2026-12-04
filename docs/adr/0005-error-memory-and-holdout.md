# ADR 0005: Error memory with human-validated root causes, measured on a holdout set

Date: 2026-12-04
Status: Accepted

## Context
After Stage 2, retrieval finds the right section 100% of the time, but the agent repeats the same
reasoning mistakes (threshold boundaries, VAT comparisons, delivery-date logic, over-refusal).
Learning from golden-set failures and re-testing on the same questions would only prove memorisation.

## Decision
- A holdout set (17 tasks) tests the same mistake patterns with different facts. It was written
  and frozen before any lesson existed. Holdout results are refused by error capture in code.
- Error capture turns failed golden-set tasks (failed in a majority of runs) and user reports into
  ERR records. An LLM proposes a category from a fixed taxonomy, a pattern-level description,
  a root cause and a suggested lesson class.
- Repeats are merged: same category and similar description (embedding similarity >= 0.80)
  increments `recurrence_count` and appends the occurrence instead of creating a new record.
- Root causes are hypotheses (`assumption`, `captured`) until a human edits and validates them.
- Knowledge retrieval is restricted to knowledge records, so errors never leak into answers.

## Consequences
- Improvement is judged on the holdout set; golden-set gains are reported but treated as "seen".
- The human review step is required before any lesson can be written from an error (3b).

## 3b: lessons and the pre-flight check
- A lesson is drafted from each validated error whose class is `reusable_lesson`. Its text is the
  human-validated preventive action, verbatim. Knowledge gaps and other classes get no lesson.
- Lessons (record type `lesson`, epistemic status `assumption`) need `approved_by` to become active
  and to be edited while active. This rule lives in the governance gate.
- Pre-flight: before answering, active lessons are retrieved by hybrid search; only lessons with
  vector similarity >= 0.30 are used, at most 3. Lesson refs are stored in the context snapshot.
  Usage counters are updated directly (telemetry, not knowledge).
- If a mistake recurs while its lesson is active, the lesson moves to `under_review`.
- Metrics: repeated error rate (failures on tasks whose mistake pattern is in error memory),
  lesson hit rate, and lessons injected on unrelated questions. `app.evaluation.compare`
  recomputes these for both runs with today's error memory and lists improved and regressed tasks.
