# ADR 0003: Baseline evaluation before any optimisation

Date: 2026-12-03
Status: Accepted

## Context
The system claims to improve accuracy, cut tokens and prevent repeated mistakes.
Without a fixed "before" measurement, none of those claims can be proven.

## Decision
- A fictional company handbook (Quillmere Supply Co., 25 documents) with planted traps:
  outdated policies, contradictions, confusable terms, buried exceptions, VAT/units,
  multi-hop and unanswerable questions.
- A frozen golden set of 40 tasks. Its SHA-256 fingerprint is stored in every report.
- Baseline agent: the whole handbook pasted into every prompt (gpt-4o-mini, temperature 0).
- Scoring: an answer is correct only if a rule check (required facts present) AND an
  independent LLM judge (gpt-4o) agree. Humans spot-check 10 answers per report.
- Each task runs 3 times to expose answer instability.

## Consequences
- Every later stage is compared against the same questions, documents, model and settings.
- The corpus is small (~3.5k tokens), so token savings in Stage 2 will look modest here;
  savings grow with corpus size, which a later, larger corpus can demonstrate.
- Changing the golden set requires a new version file, never an edit.

## Update (2026-12-04): judge v2
The first baseline (judge v1) scored 55%. A manual review of all 54 non-correct answers
found that the judge penalised correct answers for leaving out optional context from the
reference answer, and treated 2026 dates as "invented". Judge v2 grades only the essential
facts (`must_include`) and ignores date plausibility. Saved answers are re-graded with
`app.evaluation.rescore`, so the agent's answers stay identical. An over-refusal metric was
added after the review found the agent wrongly answering "not covered" on 3 tasks.
Every report records its judge version.
