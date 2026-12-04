import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ui import LABEL_ICON, setup  # noqa: E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from demo import data  # noqa: E402

setup("The journey")


def heat(value) -> str:
    """Cell colour without matplotlib: red below 50%, amber below 80%, green above."""
    if pd.isna(value):
        return ""
    colour = "#f8d7da" if value < 50 else "#fff3cd" if value < 80 else "#d1e7dd"
    return f"background-color: {colour}; color: #1a1a1a"
st.markdown(
    "Every stage answered the same **40 golden questions** (3 runs each) and, from Stage 2 on, "
    "**17 holdout questions** that test the same mistake patterns with different facts and were never "
    "used for learning. Answers are graded by a rule check plus an independent judge model."
)

rows = data.journey_table()
if not rows:
    st.info("No evaluation results found.")
    st.stop()

df = pd.DataFrame(rows).set_index("stage")

st.subheader("Accuracy by stage")
st.bar_chart(df[["golden_accuracy", "holdout_accuracy"]].rename(
    columns={"golden_accuracy": "Golden (40 questions)", "holdout_accuracy": "Holdout (17, unseen)"}),
    stack=False, y_label="% correct")

c1, c2 = st.columns(2)
with c1:
    st.subheader("Input tokens per question")
    st.bar_chart(df[["golden_tokens"]].rename(columns={"golden_tokens": "Golden"}), y_label="tokens")
    st.caption("Retrieval sends a few relevant sections instead of the whole handbook. "
               "Tools add tool definitions and extra rounds, so they cost tokens again.")
with c2:
    st.subheader("VAT & threshold questions")
    st.bar_chart(df[["golden_vat", "holdout_vat"]].rename(
        columns={"golden_vat": "Golden", "holdout_vat": "Holdout"}), stack=False, y_label="% correct")
    st.caption("Lessons could not fix arithmetic mistakes (a proven model limitation); "
               "deterministic tools could.")

st.subheader("Numbers")
st.dataframe(df.rename(columns={
    "golden_accuracy": "Golden %", "holdout_accuracy": "Holdout %", "golden_tokens": "Tokens (golden)",
    "golden_vat": "VAT golden %", "holdout_vat": "VAT holdout %", "golden_run": "Golden run",
    "holdout_run": "Holdout run"}), width="stretch")

st.subheader("Accuracy by trap type")
task_set = st.radio("Set", ["golden", "holdout"], horizontal=True, key="trap_set")
traps = pd.DataFrame(data.trap_table(task_set)).T
if not traps.empty:
    st.dataframe(traps.style.format("{:.0f}%", na_rep="-").map(heat), width="stretch")

st.subheader("Every question, every run")
st.caption("✅ correct · 🟡 partial · ❌ incorrect, for runs 1-3 at each stage. Nothing is hidden: "
           "regressions show up here too.")
matrix = pd.DataFrame(data.task_matrix(task_set))
if not matrix.empty:
    stage_cols = [c for c in matrix.columns if c not in ("task", "trap")]
    for c in stage_cols:
        matrix[c] = matrix[c].fillna("").map(lambda s: " ".join(LABEL_ICON.get(ch, ch) for ch in s))
    only_changed = st.toggle("Only questions that were not always correct")
    if only_changed:
        matrix = matrix[matrix[stage_cols].apply(lambda r: any("❌" in v or "🟡" in v for v in r), axis=1)]
    st.dataframe(matrix.set_index("task"), width="stretch", height=min(38 * (len(matrix) + 1), 800))

st.subheader("Honest notes")
st.markdown(
    "- On the holdout set one answer is worth about 2 percentage points, so small differences are "
    "directional, not precise.\n"
    "- Tools v1 broke date questions (the model tried to calculate `Friday + 1 working day`); v2 scoped the "
    "tools to numbers. v2 still has a smaller side effect on day-counting questions, documented in ADR 0006.\n"
    "- One golden question (T36) was worded ambiguously; it is recorded as a knowledge gap, not an agent error."
)
