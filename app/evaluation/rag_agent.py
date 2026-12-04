"""The Stage 2 agent: same model and prompt style as the naive agent, but it only sees the
small context package built from governed, active knowledge records.
"""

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

LESSONS_TEMPLATE = """

=== LESSONS FROM PAST MISTAKES ===
These come from mistakes made on earlier questions. Apply them where relevant.
{lessons}
=== END OF LESSONS ==="""


class RagAgent:
    def __init__(self, client, embedder, session_factory, model: str = "gpt-4o-mini",
                 temperature: float = 0.0, budget: int = DEFAULT_BUDGET, top_k: int = 8,
                 project_id: str = "quillmere", save_snapshots: bool = True, use_lessons: bool = False,
                 lesson_threshold: float | None = None, max_lessons: int | None = None):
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
                                actor="learning-agent" if self.use_lessons else "rag-agent",
                                query_vec=query_vec, lesson_refs=[h.ref for h in lessons])
        lesson_block = ""
        if lessons:
            from app.learning.preflight import format_lessons
            lesson_block = LESSONS_TEMPLATE.format(lessons=format_lessons(lessons))
        system = SYSTEM_TEMPLATE.format(not_covered=NOT_COVERED, context=pkg.text or "(no relevant sections found)",
                                        lessons=lesson_block)
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": question}],
        )
        usage = response.usage
        return AgentAnswer(
            answer=(response.choices[0].message.content or "").strip(),
            input_tokens=usage.prompt_tokens,
            output_tokens=usage.completion_tokens,
            latency_s=round(time.perf_counter() - start, 3),
            retrieved_docs=pkg.documents,
            retrieved_refs=pkg.refs,
            context_tokens=pkg.tokens,
            snapshot_ref=pkg.snapshot_ref,
            lesson_refs=[h.ref for h in lessons] if self.use_lessons else None,
            lesson_categories=[h.category for h in lessons if h.category],
        )
