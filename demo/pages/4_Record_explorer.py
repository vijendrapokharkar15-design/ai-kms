import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ui import need_database, setup  # noqa: E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from demo import data  # noqa: E402

setup("Record explorer")
st.markdown("Every record has a control record, a full version history, an append-only audit trail and "
            "typed relations. Nothing is overwritten and nothing can be silently deleted.")
if not need_database():
    st.stop()

QUICK = {
    "Old lost-device rule (superseded)": "it-device-policy.md#lost-devices",
    "New security incident rule": "sec-information-security-2026.md#reporting-security-incidents",
    "2026 meal allowance": "fin-expenses-update-2026.md#meals",
    "2024 meal allowance (superseded)": "fin-expenses-policy-2024.md#meals",
}

st.session_state.setdefault("explore_ref", "")
cols = st.columns(len(QUICK))
for col, (label, source) in zip(cols, QUICK.items()):
    if col.button(label, width="stretch"):
        st.session_state["explore_ref"] = data.ref_for_source(source) or ""

ref = st.text_input("Record ref (KN-, ERR-, LES-, CTX-, DEC-)", key="explore_ref")
if not ref:
    st.stop()

found = data.explore(ref)
if found is None:
    st.error(f"No record {ref}")
    st.stop()

rec = found["record"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Type", rec["record_type"])
c2.metric("Status", rec["lifecycle_status"])
c3.metric("Version", rec["version"])
c4.metric("Validation", rec["validation_status"])
st.markdown(f"### {rec['ref']}: {rec['title']}")
st.write(rec["summary"])

with st.expander("Control record (all fields)"):
    st.json(rec)

st.subheader("Version history")
st.dataframe(pd.DataFrame(found["versions"]), width="stretch", hide_index=True)

st.subheader("Audit trail")
st.dataframe(pd.DataFrame(found["audit"]), width="stretch", hide_index=True)
st.caption("A database trigger blocks UPDATE, DELETE and TRUNCATE on the audit log and version history.")

st.subheader("Relations")
relations = pd.DataFrame(found["relations"])
if relations.empty:
    st.caption("No relations.")
else:
    st.dataframe(relations, width="stretch", hide_index=True)
