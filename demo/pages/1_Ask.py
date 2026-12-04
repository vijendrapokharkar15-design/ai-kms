import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ui import need_database, runs_badge, setup  # noqa: E402

import streamlit as st  # noqa: E402

from demo import data  # noqa: E402

setup("Ask the system")

LIVE_LIMIT = int(os.environ.get("DEMO_LIVE_LIMIT", "20"))
AGENTS = {"naive": "Naive (whole handbook)", "rag": "Retrieval (Stage 2)",
          "learning": "Learning (Stage 3: + lessons)", "tools": "Tools (+ arithmetic tools)"}

with st.sidebar:
    mode = st.radio("Mode", ["Replay saved answers", "Live"], help="Replay costs nothing and needs no API key.")
    agent = st.selectbox("Agent", list(AGENTS), index=3, format_func=AGENTS.get)
    compare = st.toggle("Compare with another agent")
    other = st.selectbox("Second agent", [a for a in AGENTS if a != agent], index=1,
                         format_func=AGENTS.get) if compare else None


def lesson_texts(refs):
    if not refs:
        return []
    try:
        with data._session() as session:
            return data.lessons_by_refs(session, refs)
    except Exception:
        return [{"ref": r, "lesson": "(lesson text needs the database)", "category": ""} for r in refs]


def show_replay(column, payload, agent_key):
    with column:
        st.markdown(f"#### {AGENTS[agent_key]}")
        if payload is None:
            st.info("No saved run for this agent and question set.")
            return
        st.markdown(f"**Runs:** {runs_badge(payload['runs'])}  ·  graded **{payload['label']}** (run {payload['run']})")
        if payload["label"] == "correct":
            st.success(payload["answer"])
        else:
            st.error(payload["answer"])
        st.caption(f"Judge: {payload['judge_reason']}")
        m1, m2, m3 = st.columns(3)
        m1.metric("Input tokens", f"{payload['input_tokens']:,}")
        m2.metric("Latency", f"{payload['latency_s']}s")
        m3.metric("Cost", f"${payload['agent_cost_usd']:.5f}")
        if payload.get("retrieved_refs"):
            with st.expander(f"Retrieved sections ({len(payload['retrieved_refs'])})"):
                st.write(", ".join(payload["retrieved_refs"]))
                st.caption("Documents: " + ", ".join(payload.get("retrieved_docs") or []))
        if payload.get("lesson_refs"):
            with st.expander(f"Lessons from past mistakes ({len(payload['lesson_refs'])})"):
                for l in lesson_texts(payload["lesson_refs"]):
                    st.markdown(f"- **{l['ref']}** ({l.get('category', '')}): {l['lesson']}")
        if payload.get("tool_calls"):
            with st.expander(f"Tool calls ({len(payload['tool_calls'])})"):
                for c in payload["tool_calls"]:
                    out = c["output"].get("statement") or c["output"]
                    st.code(f"{c['tool']}({c['arguments']})\n-> {out}", language="text")
        if payload.get("snapshot_ref"):
            st.caption(f"Context snapshot: {payload['snapshot_ref']} (open it in the Record explorer)")


def show_live(column, payload, agent_key, naive_tokens):
    with column:
        st.markdown(f"#### {AGENTS[agent_key]}")
        st.info(payload["answer"])
        m1, m2, m3 = st.columns(3)
        delta = (f"{100 * (payload['input_tokens'] / naive_tokens - 1):+.0f}% vs naive"
                 if naive_tokens and agent_key != "naive" else None)
        m1.metric("Input tokens", f"{payload['input_tokens']:,}", delta, delta_color="inverse")
        m2.metric("Latency", f"{payload['latency_s']}s")
        m3.metric("Cost", f"${payload['cost_usd']:.5f}")
        if payload["retrieved"]:
            with st.expander(f"Retrieved sections ({len(payload['retrieved'])})", expanded=True):
                for h in payload["retrieved"]:
                    eff = f" · effective {h['effective_date']}" if h.get("effective_date") else ""
                    st.markdown(f"**[{h['ref']}] {h['title']}**{eff}  \n"
                                f"score {h['score']} · similarity {h['similarity']} · {', '.join(h['signals'])}")
                    st.caption(h["body"][:400])
        if payload["lessons"]:
            with st.expander(f"Lessons from past mistakes ({len(payload['lessons'])})", expanded=True):
                for l in payload["lessons"]:
                    st.markdown(f"- **{l['ref']}** ({l['category']}, similarity {l['similarity']}): {l['lesson']}")
        if payload["tool_calls"]:
            with st.expander(f"Tool calls ({len(payload['tool_calls'])})", expanded=True):
                for c in payload["tool_calls"]:
                    out = c["output"].get("statement") or c["output"]
                    st.code(f"{c['tool']}({c['arguments']})\n-> {out}", language="text")
        if payload["snapshot_ref"]:
            st.caption(f"Saved as context snapshot {payload['snapshot_ref']} (open it in the Record explorer)")


chosen = [agent] + ([other] if other else [])

if mode == "Replay saved answers":
    task_set = st.radio("Question set", ["golden", "holdout"], horizontal=True,
                        help="Holdout questions were never used for learning.")
    qs = data.questions(task_set)
    pick = st.selectbox("Question", qs, format_func=lambda q: f"{q['id']}  ·  {q['question']}")
    with st.expander("Expected answer"):
        st.write(pick["expected"])
        st.caption(f"Trap type: {pick['trap']}")
    run_no = st.radio("Run", [1, 2, 3], horizontal=True, help="Each question was answered three times.")
    columns = st.columns(len(chosen))
    for col, a in zip(columns, chosen):
        show_replay(col, data.replay(task_set, pick["id"], a, run_no), a)

else:
    if not data.access_code_ok(st.session_state.get("access_code")):
        st.info("Live mode calls OpenAI, so it is protected by an access code. "
                "Replay mode shows every saved answer for free.")
        code = st.text_input("Access code", type="password")
        if st.button("Unlock live mode"):
            if data.access_code_ok(code):
                st.session_state["access_code"] = code
                st.rerun()
            st.error("That code is not right.")
        st.stop()
    if not data.openai_configured():
        st.warning("Live mode needs OPENAI_API_KEY in .env. Replay mode works without it.")
        st.stop()
    if any(a != "naive" for a in chosen) and not need_database():
        st.stop()
    st.session_state.setdefault("live_used", 0)
    left = LIVE_LIMIT - st.session_state["live_used"]
    cap = data.daily_limit()
    if cap is not None:
        used_today = data.live_used_today()
        left = min(left, cap - used_today)
        if used_today + len(chosen) > cap:
            st.warning(f"The daily limit of {cap} live answers has been reached. Replay mode still works, "
                       "and the limit resets at midnight UTC.")
            st.stop()
    st.caption(f"Live questions left: {left}")
    question = st.text_area("Your question", "I want to buy office chairs costing £2,520 including VAT. "
                                             "Who needs to approve the purchase?")
    if st.button("Ask", type="primary", disabled=left <= 0 or not question.strip()):
        st.session_state["live_used"] += 1
        naive_tokens = data.naive_reference_tokens()
        columns = st.columns(len(chosen))
        for col, a in zip(columns, chosen):
            with st.spinner(f"Asking {AGENTS[a]}..."):
                payload = data.live_answer(question, a)
            show_live(col, payload, a, naive_tokens)
