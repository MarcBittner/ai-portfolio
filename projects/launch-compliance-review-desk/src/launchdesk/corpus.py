import re
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).parent / "data"
SECTION_ID = re.compile(r"\b[A-Z]{3} \d+\.\d+\b")


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    policy: str
    text: str
    refs: tuple[str, ...]


def load_sections(folder: Path = DATA / "policies") -> list[Section]:
    """One chunk per numbered section, carrying its policy title and the sections it points to."""
    out = []
    for path in sorted(folder.glob("*.md")):
        head, *parts = path.read_text().split("\n## ")
        policy = head.split("|", 1)[1].strip()
        for part in parts:
            first, body = part.split("\n", 1)
            sid = SECTION_ID.match(first).group(0)
            text = body.strip()
            refs = tuple(r for r in SECTION_ID.findall(text) if r != sid)
            out.append(Section(sid, first[len(sid) :].strip(), policy, text, refs))
    return out
