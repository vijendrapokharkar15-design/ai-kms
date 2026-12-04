import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ui import need_database, setup  # noqa: E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from demo import data  # noqa: E402

setup("Error memory")
st.markdown(
    "Failed golden-set answers become **error records**. A person validates each root cause, lessons are "
    "drafted from the validated preventive actions and only used after approval. If a mistake recurs "
    "despite its lesson, the lesson is sent back for review automatically."
)
if not need_database():
    st.stop()

errors = pd.DataFrame(data.errors_table())
lessons = pd.DataFrame(data.lessons_table())

st.subheader("Errors")
if errors.empty:
    st.info("No errors captured yet.")
else:
    st.dataframe(errors.set_index("ref"), width="stretch")

st.subheader("Lessons")
if lessons.empty:
    st.info("No lessons drafted yet.")
else:
    st.dataframe(lessons.set_index("ref"), width="stretch")
    st.caption("active = used in the pre-flight check · under_review = its mistake recurred · "
               "archived = rejected (kept for audit)")

st.subheader("The story of one mistake")
if not errors.empty:
    default = next((i for i, r in errors.iterrows() if r["resolution"] == "mitigated"), 0)
    ref = st.selectbox("Error", errors["ref"].tolist(), index=int(default))
    events = pd.DataFrame(data.story(ref))
    if not events.empty:
        st.dataframe(events, width="stretch", hide_index=True)
        st.caption("Built from the append-only audit log of the error and every lesson derived from it.")

st.subheader("Conflict reviews (superseded knowledge)")
reviews = pd.DataFrame(data.conflict_reviews())
if reviews.empty:
    st.info("No conflict reviews yet.")
else:
    st.dataframe(reviews.set_index("id"), width="stretch")
    st.caption("Each row is a 'newer section replaces older section' candidate. Approved ones hid the old "
               "section from retrieval; rejected ones were false alarms caught by a person.")
