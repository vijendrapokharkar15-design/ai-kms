"""The Stage 2 agent: same model and prompt style as the naive agent, but it only sees the
small context package built from governed, active knowledge records.
"""

import json
import time

from app.evaluation.naive_agent import NOT_COVERED, AgentAnswer
from app.retrieval.context import DEFAULT_BUDGET, build_context

SYSTEM_TEMPLATE = """You are the internal assistant for Quillmere Supply Co.
Answer the employee's question using only the handbook sections below. They were selected
for this question and are all current.
Be concise: give the answer first, then a one-sentence justification.
If these sections do not answer the question, reply exactly: "{not_covered}"

=== RELEVANT HANDBOOK SECTIONS ===
{context}
=== END OF SECTIONS ==={lessons}"""

TOOLS_INSTRUCTION = """

You have exact arithmetic tools for numbers. Use them for money amounts, percentages, VAT conversion,
and comparing an amount against a limit or threshold. Do not do that arithmetic in your head.
The tools cannot handle days, dates or times: count days and work out dates yourself.
After using tools, apply the handbook rule to the exact results."""

MAX_TOOL_ROUNDS = 4

LESSONS_TEMPLATE = """

=== LESSONS FROM PAST MISTAKES ===
These come from mistakes made on earlier questions. Apply them where relevant.
{lessons}
=== END OF LESSONS ==="""


class RagAgent:
    def __init__(self, client, embedder, session_factory, model: str = "gpt-4o-mini",
                 temperature: float = 0.0, budget: int = DEFAULT_BUDGET, top_k: int = 8,
                 project_id: str = "quillmere", save_snapshots: bool = True, use_lessons: bool = False,
                 lesson_threshold: float | None = None, max_lessons: int | None = None,
                 use_tools: bool = False, actor: str | None = None):
        self.client = client
        self.embedder = embedder
        self.session_factory = session_factory
        self.model = model
        self.temperature = temperature
        self.budget = budget
        self.top_k = top_k
        self.project_id = project_id
        self.save_snapshots = save_snapshots
        self.use_lessons = use_lessons
        self.lesson_threshold = lesson_threshold
        self.max_lessons = max_lessons
        self.use_tools = use_tools
        self.actor = actor

    def answer(self, question: str) -> AgentAnswer:
        start = time.perf_counter()
        query_vec = self.embedder.embed([question])[0]
        lessons = []
        with self.session_factory() as session:
            if self.use_lessons:
                from app.learning import preflight
                lessons = preflight.relevant_lessons(
                    session, question, self.embedder, project_id=self.project_id, query_vec=query_vec,
                    min_similarity=self.lesson_threshold or preflight.DEFAULT_MIN_SIMILARITY,
                    max_lessons=self.max_lessons or preflight.DEFAULT_MAX_LESSONS)
            pkg = build_context(session, question, self.embedder, budget=self.budget, top_k=self.top_k,
                                project_id=self.project_id, save_snapshot=self.save_snapshots,
                                actor=self.actor or ("learning-agent" if self.use_lessons else "rag-agent"),
                                query_vec=query_vec, lesson_refs=[h.ref for h in lessons])
        lesson_block = ""
        if lessons:
            from app.learning.preflight import format_lessons
            lesson_block = LESSONS_TEMPLATE.format(lessons=format_lessons(lessons))
        system = SYSTEM_TEMPLATE.format(not_covered=NOT_COVERED, context=pkg.text or "(no relevant sections found)",
                                        lessons=lesson_block)
        messages = [{"role": "system", "content": system + (TOOLS_INSTRUCTION if self.use_tools else "")},
                    {"role": "user", "content": question}]
        answer, in_tokens, out_tokens, calls = self._complete(messages)
        return AgentAnswer(
            answer=answer,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            tool_calls=calls if self.use_tools else None,
            retrieved=[{"ref": h.ref, "title": h.title, "effective_date": h.effective_date,
                        "score": round(h.score, 5), "similarity": h.similarity, "signals": h.signals,
                        "body": h.body} for h in pkg.hits],
            lessons=[{"ref": h.ref, "category": h.category, "lesson": h.lesson, "similarity": h.similarity}
                     for h in lessons],
            latency_s=round(time.perf_counter() - start, 3),
            retrieved_docs=pkg.documents,
            retrieved_refs=pkg.refs,
            context_tokens=pkg.tokens,
            snapshot_ref=pkg.snapshot_ref,
            lesson_refs=[h.ref for h in lessons] if self.use_lessons else None,
            lesson_categories=[h.category for h in lessons if h.category],
        )

    def _complete(self, messages: list[dict]) -> tuple[str, int, int, list[dict]]:
        """One model call, or a tool-calling loop when tools are enabled."""
        from app.evaluation.tools import TOOL_SPECS, run_tool

        in_tokens = out_tokens = 0
        calls: list[dict] = []
        for round_no in range(MAX_TOOL_ROUNDS + 1):
            kwargs = {}
            if self.use_tools:
                # last round: no more tools, the model must answer
                kwargs = {"tools": TOOL_SPECS, "tool_choice": "none" if round_no == MAX_TOOL_ROUNDS else "auto"}
            response = self.client.chat.completions.create(
                model=self.model, temperature=self.temperature, messages=messages, **kwargs)
            in_tokens += response.usage.prompt_tokens
            out_tokens += response.usage.completion_tokens
            message = response.choices[0].message
            tool_calls = getattr(message, "tool_calls", None) or []
            if not tool_calls:
                return (message.content or "").strip(), in_tokens, out_tokens, calls

            messages.append({"role": "assistant", "content": message.content or "", "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in tool_calls]})
            for tc in tool_calls:
                output = run_tool(tc.function.name, tc.function.arguments)
                calls.append({"tool": tc.function.name, "arguments": tc.function.arguments, "output": output})
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(output)})
        return "", in_tokens, out_tokens, calls  # unreachable: the last round forbids tools
