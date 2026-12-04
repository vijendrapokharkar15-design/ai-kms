"""Scores an answer two ways: a rule check and an independent LLM judge.

An answer counts as CORRECT only when both agree:
  - rule check: every must_include fact is present
  - judge: verdict is "correct"
"""

import json
import re
from dataclasses import dataclass

from app.evaluation.dataset import Task

# Bump this whenever the judge prompt or grading rules change, so reports are never mixed up.
JUDGE_VERSION = "v2"

JUDGE_PROMPT = """You are grading an AI assistant's answer to an employee question about a company handbook.

Question: {question}
Reference answer: {expected}
Essential facts the answer must convey: {essentials}
{trap_line}
Assistant's answer: {answer}

Grading rules:
- Grade only whether the assistant gives the correct ESSENTIAL answer to the question that was asked.
- The reference answer may contain extra context. Leaving out that extra context is NOT a reason to downgrade.
- Wording, formatting and extra harmless detail do not matter.
- The handbook may contain dates later than your training data. Never treat a date as invented or as being in the future.

Verdicts:
- "correct": the essential answer is right and is not contradicted anywhere in the answer.
- "partial": the essential answer appears but is contradicted or hedged against a wrong answer,
  or only part of a multi-part question is answered.
- "incorrect": the essential answer is wrong, a known trap value is given as the answer, the assistant
  says the handbook does not cover something that it does cover, or it answers a question the
  reference says the handbook does not cover.

Reply with JSON only: {{"verdict": "correct" | "partial" | "incorrect", "reason": "<one sentence>"}}"""

# Phrases the agent uses when it claims the handbook has no answer.
REFUSAL_PHRASES = ("does not cover", "doesn't cover", "not covered", "no information")


def is_refusal(answer: str) -> bool:
    text = answer.lower().replace("\u2019", "'")
    return any(p in text for p in REFUSAL_PHRASES)


def essentials_text(task: Task) -> str:
    parts = []
    for item in task.must_include:
        options = item if isinstance(item, list) else [item]
        parts.append(" or ".join(f'"{o}"' for o in options))
    return "; ".join(parts) if parts else "(see reference answer)"


VERDICTS = ("correct", "partial", "incorrect")


def _normalise(text: str) -> str:
    text = text.lower().replace("’", "'").replace(" ", " ")
    return re.sub(r"\s+", " ", text)


@dataclass
class RuleResult:
    passed: bool
    missing: list
    trap_mentioned: bool


def rule_check(task: Task, answer: str) -> RuleResult:
    text = _normalise(answer)
    missing = []
    for item in task.must_include:
        options = item if isinstance(item, list) else [item]
        if not any(_normalise(str(opt)) in text for opt in options):
            missing.append(options)
    trap = bool(task.trap_answer) and _normalise(task.trap_answer) in text
    return RuleResult(passed=not missing, missing=missing, trap_mentioned=trap)


@dataclass
class JudgeResult:
    verdict: str
    reason: str
    input_tokens: int = 0
    output_tokens: int = 0


def judge(client, task: Task, answer: str, model: str = "gpt-4o") -> JudgeResult:
    trap_line = f"Known wrong (trap) answer: {task.trap_answer}" if task.trap_answer else ""
    prompt = JUDGE_PROMPT.format(question=task.question, expected=task.expected_answer,
                                 essentials=essentials_text(task), trap_line=trap_line, answer=answer)
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}],
    )
    usage = response.usage
    try:
        data = json.loads(response.choices[0].message.content or "{}")
        verdict = str(data.get("verdict", "")).lower()
        reason = str(data.get("reason", ""))
    except json.JSONDecodeError:
        verdict, reason = "", "judge returned invalid JSON"
    if verdict not in VERDICTS:
        verdict, reason = "incorrect", f"unparseable judge verdict: {reason or verdict}"
    return JudgeResult(verdict=verdict, reason=reason,
                       input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens)


def final_label(rule: RuleResult, judged: JudgeResult) -> str:
    """correct only if both checks agree; partial if either sees partial credit."""
    if rule.passed and judged.verdict == "correct":
        return "correct"
    if judged.verdict in ("correct", "partial") or rule.passed:
        return "partial"
    return "incorrect"
