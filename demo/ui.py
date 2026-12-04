"""Shared Streamlit helpers for the demo pages."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # `streamlit run demo/Home.py` only puts demo/ on the path
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

LABEL_ICON = {"c": "✅", "p": "🟡", "i": "❌"}


def setup(title: str) -> None:
    st.set_page_config(page_title=f"{title} | AI Knowledge Management System", layout="wide")
    st.title(title)


def runs_badge(runs: str) -> str:
    """'cic' -> '✅ ❌ ✅'"""
    return " ".join(LABEL_ICON.get(ch, ch) for ch in runs)


def database_ok() -> bool:
    try:
        from demo import data
        data.counts()
        return True
    except Exception:
        return False


def need_database() -> bool:
    if database_ok():
        return True
    st.warning("The database is not reachable. Start it with `docker compose up -d` and reload this page.")
    return False
