# ADR 0006: Deterministic arithmetic tools for proven model limitations

Date: 2026-12-04
Status: Accepted

## Context
Stage 3 showed that lessons fix procedural mistakes (cut-off dates) but not arithmetic ones:
with the right lesson in the prompt, gpt-4o-mini still said "£2,100 is over £2,500".
ERR-000255 (boundary) and ERR-000256 (comparison) were reclassified as model limitations
and their lessons archived.

## Decision
- Three generic tools via OpenAI function calling: `vat_convert`, `compare`, `calculate`.
  No handbook thresholds or rules are encoded in them, so the holdout test stays fair.
- `calculate` parses with Python's AST and allows only numbers, + - * / %, and brackets.
  It never uses eval(). Tool errors are returned to the model, never raised.
- The agent may use up to 4 tool rounds; the last round forbids tools so it must answer.
  Every tool call (name, arguments, output) is stored in the evaluation results.
- New agent option `tools` = learning agent + tools, so the comparison isolates the tools.
- Errors are marked `mitigated` (with a note) only when a comparison shows the fix works.

## Consequences
- More input tokens and latency per arithmetic question (tool definitions, extra rounds).
- Reading problems such as over-refusal are not addressed by tools.

## Update: tools v2 (tool overreach)
The first tools run fixed arithmetic (holdout arithmetic accuracy 77.8% -> 88.9%, golden 25.0% -> 41.7%)
but broke date questions: the model called `calculate("Friday + 1 working day")`, got parse errors and
lost the date reasoning that LES-000262 had fixed (golden T33 regressed as well as holdout H09, H10).
v2 scopes the instruction and tool descriptions to numbers only, and `calculate` refuses words and clock
times with a message telling the model to count days itself. The fix is justified by the golden-set T33
regression alone. Runs record `tools_version`. This is the last change measured on holdout v1; further
experiments need a new holdout set.
