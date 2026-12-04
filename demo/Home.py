"""Home page. Run from the project folder:  streamlit run demo/Home.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ui import database_ok, setup  # noqa: E402  (ui puts the project root on the path)

import streamlit as st

from demo import data

setup("AI Knowledge Management System")

st.markdown(
    "Long-term memory, error memory and a learning loop for AI agents, built on a fictional company "
    "handbook (Quillmere Supply Co.). Every piece of knowledge is a **versioned control record**, every "
    "change is **audited**, outdated knowledge is **superseded with human approval**, and the agent "
    "**learns from validated mistakes**, measured on questions it has never seen."
)

rows = data.journey_table()
if rows:
    first, last = rows[0], rows[-1]
    holdout = [r for r in rows if r["holdout_accuracy"] is not None]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Golden accuracy", f"{last['golden_accuracy']}%",
              f"{last['golden_accuracy'] - first['golden_accuracy']:+.1f} pts vs naive")
    if len(holdout) >= 2:
        c2.metric("Holdout accuracy (unseen)", f"{holdout[-1]['holdout_accuracy']}%",
                  f"{holdout[-1]['holdout_accuracy'] - holdout[0]['holdout_accuracy']:+.1f} pts vs Stage 2")
    retrieval = next((r for r in rows if r["stage"].startswith("Stage 2")), None)
    if retrieval and first["golden_tokens"]:
        saving = 100 * (1 - retrieval["golden_tokens"] / first["golden_tokens"])
        c3.metric("Tokens per question", f"{retrieval['golden_tokens']:,}", f"-{saving:.0f}% with retrieval",
                  delta_color="inverse")
    if last.get("golden_vat") is not None:
        c4.metric("VAT & threshold questions", f"{last['golden_vat']}%",
                  f"{last['golden_vat'] - (first.get('golden_vat') or 0):+.1f} pts vs naive")
else:
    st.info("No evaluation results found in eval/results yet.")

st.subheader("What to look at")
st.markdown(
    "- **Ask**: ask a question and see why the answer came out that way: retrieved sections, lessons "
    "from past mistakes, tool calls, tokens and the saved context snapshot.\n"
    "- **Journey**: accuracy and token use at every stage, on the golden set and the unseen holdout set, "
    "including what got worse.\n"
    "- **Error memory**: mistakes, their validated root causes, lessons, and the full story of each one.\n"
    "- **Record explorer**: any record's control fields, version history, audit trail and relations."
)

if database_ok():
    counts = data.counts()
    st.caption(
        f"Live database: {counts.get('knowledge', 0)} knowledge sections, {counts.get('error', 0)} errors, "
        f"{counts.get('lesson', 0)} lessons, {counts.get('context_snapshot', 0)} context snapshots, "
        f"{counts.get('audit_entries', 0):,} audit entries."
    )
else:
    st.caption("Database not connected: replay mode and the journey still work from saved results.")
