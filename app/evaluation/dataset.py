"""Loads the handbook corpus and the frozen golden task set, with fingerprints.

The fingerprints (SHA-256) are stored in every report, so a later comparison can
prove it used exactly the same questions and documents as the baseline.
"""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import yaml

EVAL_DIR = Path(__file__).resolve().parents[2] / "eval"
CORPUS_DIR = EVAL_DIR / "corpus"
GOLDEN_SET_PATH = EVAL_DIR / "golden_set.yaml"
RESULTS_DIR = EVAL_DIR / "results"

TRAP_TYPES = (
    "none", "outdated_policy", "confusable_terms", "contradiction",
    "buried_exception", "vat_units", "multi_hop", "unanswerable",
)


@dataclass(frozen=True)
class Document:
    name: str
    text: str


@dataclass(frozen=True)
class Task:
    id: str
    question: str
    expected_answer: str
    must_include: list = field(default_factory=list)  # items: str or list[str] of alternatives
    source_docs: list = field(default_factory=list)
    trap_type: str = "none"
    difficulty: str = "medium"
    trap_answer: str | None = None


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_corpus(corpus_dir: Path = CORPUS_DIR) -> list[Document]:
    # Normalise line endings so the fingerprint is the same on Windows and Linux.
    return [
        Document(name=p.name, text=p.read_text(encoding="utf-8").replace("\r\n", "\n").strip())
        for p in sorted(corpus_dir.glob("*.md"))
    ]


def corpus_fingerprint(docs: list[Document]) -> str:
    joined = "\n\n".join(f"{d.name}\n{d.text}" for d in docs)
    return _sha256(joined.encode("utf-8"))


def load_golden_set(path: Path = GOLDEN_SET_PATH) -> tuple[list[Task], str, int]:
    """Returns (tasks, fingerprint, version)."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    data = yaml.safe_load(raw)
    tasks = [Task(**t) for t in data["tasks"]]
    return tasks, _sha256(raw), data.get("version", 1)
