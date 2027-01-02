"""A folder of text papers: one file per paper, the file name says which paper it is."""

from dataclasses import dataclass, field
from pathlib import Path

SHOWN = Path(__file__).parent / "data" / "papers"
TERM_SHEET = "term-sheet"
PAGE_BREAK = "\n=== page ===\n"

NAMES = {
    "term-sheet": "Term sheet",
    "site-lease": "Site lease",
    "lease-amendment-1": "Lease amendment 1",
    "lease-amendment-2": "Lease amendment 2",
    "landlord-certificate": "Landlord's certificate",
    "grid-agreement": "Grid connection agreement",
    "grid-amendment": "Grid agreement amendment",
    "capacity-contract": "Contract with the capacity buyer",
    "construction-contract": "Construction contract",
    "battery-supply": "Battery supply contract",
    "county-permit": "County permit",
    "environmental-report": "Environmental site report",
    "engineer-report": "Independent engineer's report",
    "engineer-report-draft": "Engineer's report, old draft",
    "title-commitment": "Title insurance commitment",
    "insurance-certificate": "Insurance certificate",
    "equity-letter": "Equity letter",
    "financial-model": "Financial model summary",
}


@dataclass
class Paper:
    kind: str
    pages: list[str]

    @property
    def draft(self):
        return "DRAFT" in self.pages[0].split("\n", 1)[0]


@dataclass
class Folder:
    papers: dict[str, Paper] = field(default_factory=dict)

    def add(self, kind, text):
        self.papers[kind] = Paper(kind, text.strip().split(PAGE_BREAK))

    def replace(self, kind, old, new):
        pages = self.papers[kind].pages
        if not any(old in p for p in pages):
            raise ValueError(f"{kind} does not hold {old!r}")
        self.papers[kind] = Paper(kind, [p.replace(old, new) for p in pages])
        return self

    def count(self):
        """Papers of the project; the term sheet is what they are checked against."""
        return len([k for k in self.papers if k != TERM_SHEET])


def load(path):
    folder = Folder()
    for file in sorted(Path(path).glob("*.txt")):
        folder.add(file.stem, file.read_text(encoding="utf-8")[:40_000])
    if TERM_SHEET not in folder.papers:
        raise ValueError(f"no {TERM_SHEET}.txt in {path}")
    return folder
