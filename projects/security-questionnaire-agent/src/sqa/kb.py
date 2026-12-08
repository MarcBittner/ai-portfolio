"""Knowledge base: markdown policies split into sections, PII redacted before indexing."""
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

DATA = Path(__file__).parent / "data"
AS_OF = date.fromisoformat("2026-12-01")
STALE_DAYS = 365

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{8,}\d")
_IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_SECTION = re.compile(r"^## (.+?) \[([a-z]+\.[a-z]+)\]$")


@dataclass(frozen=True)
class Section:
    id: str
    doc: str
    doc_title: str
    heading: str
    text: str
    reviewed: date

    @property
    def age_days(self) -> int:
        return (AS_OF - self.reviewed).days

    @property
    def stale(self) -> bool:
        return self.age_days > STALE_DAYS


def redact(text: str) -> tuple[str, int]:
    n = 0
    for pat, tag in ((_EMAIL, "[EMAIL]"), (_PHONE, "[PHONE]"), (_IPV4, "[IP]")):
        text, k = pat.subn(tag, text)
        n += k
    return text, n


def _parse(path: Path) -> tuple[list[Section], int]:
    title, reviewed, sections, redactions = "", None, [], 0
    cur: tuple[str, str] | None = None
    buf: list[str] = []

    def close() -> int:
        if not cur:
            return 0
        body, k = redact(" ".join(buf).strip())
        sections.append(Section(cur[1], path.stem, title, cur[0], body, reviewed))
        return k

    for line in path.read_text().splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("Reviewed:"):
            reviewed = date.fromisoformat(line.split(":", 1)[1].strip())
        elif m := _SECTION.match(line):
            redactions += close()
            cur, buf = (m.group(1), m.group(2)), []
        elif cur and line.strip():
            buf.append(line.strip())
    redactions += close()
    return sections, redactions


def load_kb() -> tuple[list[Section], int]:
    sections: list[Section] = []
    redactions = 0
    for path in sorted((DATA / "kb").glob("*.md")):
        secs, k = _parse(path)
        sections += secs
        redactions += k
    return sections, redactions


def load_past_answers() -> list[dict]:
    return json.loads((DATA / "past_answers.json").read_text())


def load_json(name: str):
    return json.loads((DATA / name).read_text())
