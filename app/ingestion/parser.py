"""Splits handbook markdown documents into sections with metadata.

Expected document shape:
    # Title
    Document owner: Finance
    Effective: 1 March 2026
    <optional intro text>          -> section "Scope"
    ## Section heading             -> one section each
"""

import hashlib
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

_OWNER = re.compile(r"^document owner:\s*(.+)$", re.IGNORECASE)
_EFFECTIVE = re.compile(r"^effective:\s*(.+)$", re.IGNORECASE)


@dataclass(frozen=True)
class Section:
    document: str        # file name, e.g. fin-expenses-update-2026.md
    document_title: str
    owner: str | None
    effective_date: date | None
    area: str            # file-name prefix: hr, fin, it, sec, ops, sales, company
    section: str
    body: str

    @property
    def source_reference(self) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", self.section.lower()).strip("-")
        return f"{self.document}#{slug}"

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(f"{self.document_title}\n{self.section}\n{self.body}".encode("utf-8")).hexdigest()

    @property
    def embedding_text(self) -> str:
        return f"{self.document_title} - {self.section}\n{self.body}"


def _parse_date(text: str) -> date | None:
    for fmt in ("%d %B %Y", "%Y-%m-%d", "%d %b %Y"):
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_document(path: Path) -> list[Section]:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    lines = text.split("\n")

    title = path.stem
    owner = None
    effective = None
    intro: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    current: list[str] | None = None

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# ") and not sections and title == path.stem:
            title = stripped[2:].strip()
        elif stripped.startswith("## "):
            current = []
            sections.append((stripped[3:].strip(), current))
        elif current is None and (m := _OWNER.match(stripped)):
            owner = m.group(1).strip()
        elif current is None and (m := _EFFECTIVE.match(stripped)):
            effective = _parse_date(m.group(1))
        elif current is None:
            intro.append(line)
        else:
            current.append(line)

    def clean(block: list[str]) -> str:
        return "\n".join(block).strip()

    area = path.stem.split("-")[0]
    result = []
    intro_text = clean(intro)
    if intro_text:
        # A document with no "##" headings is a single section.
        result.append(("Scope" if sections else "Main", intro_text))
    seen: dict[str, int] = {}
    for name, block in sections:
        body = clean(block)
        if not body:
            continue
        seen[name] = seen.get(name, 0) + 1
        result.append((name if seen[name] == 1 else f"{name} ({seen[name]})", body))

    return [
        Section(document=path.name, document_title=title, owner=owner, effective_date=effective,
                area=area, section=name, body=body)
        for name, body in result
    ]


def parse_folder(folder: Path) -> list[Section]:
    sections: list[Section] = []
    for path in sorted(folder.glob("*.md")):
        sections.extend(parse_document(path))
    return sections
