"""Shared Streamlit helpers for the demo pages."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # `streamlit run demo/Home.py` only puts demo/ on the path
    sys.path.insert(0, str(ROOT))

import os  # noqa: E402

import streamlit as st  # noqa: E402


def load_secrets_into_env(secrets) -> list[str]:
    """Streamlit Cloud keeps secrets in st.secrets; the app reads settings from environment variables.
    Copies top-level string secrets into os.environ without overriding anything already set."""
    copied = []
    for key, value in dict(secrets).items():
        if isinstance(value, (str, int, float)) and key not in os.environ:
            os.environ[key] = str(value)
            copied.append(key)
    return copied


try:  # no secrets file locally is normal
    load_secrets_into_env(st.secrets)
except Exception:
    pass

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
