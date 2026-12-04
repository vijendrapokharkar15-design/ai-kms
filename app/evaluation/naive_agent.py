"""The baseline "send everything" agent.

It pastes the WHOLE handbook into every prompt. No retrieval, no memory,
no error checks. Stage 2 onwards must beat its accuracy and token usage.
"""

import time
from dataclasses import dataclass, field

from app.evaluation.dataset import Document

NOT_COVERED = "The handbook does not cover this."

SYSTEM_TEMPLATE = """You are the internal assistant for Quillmere Supply Co.
Answer the employee's question using only the company handbook below.
Be concise: give the answer first, then a one-sentence justification.
If the handbook does not answer the question, reply exactly: "{not_covered}"

=== COMPANY HANDBOOK ===
{handbook}
=== END OF HANDBOOK ==="""


@dataclass
class AgentAnswer:
    answer: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    # Filled by retrieval-based agents only:
    retrieved_docs: list[str] | None = None
    retrieved_refs: list[str] = field(default_factory=list)
    context_tokens: int | None = None
    snapshot_ref: str | None = None
    # Filled by the learning agent only:
    lesson_refs: list[str] | None = None
    lesson_categories: list[str] = field(default_factory=list)
    # Filled by the tools agent only: [{"tool", "arguments", "output"}]
    tool_calls: list[dict] | None = None
    # Explanation details for the demo (not stored in evaluation results):
    retrieved: list[dict] | None = None   # sections with scores
    lessons: list[dict] | None = None     # lesson texts used


def build_system_prompt(docs: list[Document]) -> str:
    handbook = "\n\n".join(f"### Document: {d.name}\n{d.text}" for d in docs)
    return SYSTEM_TEMPLATE.format(not_covered=NOT_COVERED, handbook=handbook)


class NaiveAgent:
    def __init__(self, client, docs: list[Document], model: str = "gpt-4o-mini", temperature: float = 0.0):
        self.client = client
        self.model = model
        self.temperature = temperature
        self.system_prompt = build_system_prompt(docs)

    def answer(self, question: str) -> AgentAnswer:
        start = time.perf_counter()
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": question},
            ],
        )
        latency = time.perf_counter() - start
        usage = response.usage
        return AgentAnswer(
            answer=(response.choices[0].message.content or "").strip(),
            input_tokens=usage.prompt_tokens,
            output_tokens=usage.completion_tokens,
            latency_s=round(latency, 3),
        )
