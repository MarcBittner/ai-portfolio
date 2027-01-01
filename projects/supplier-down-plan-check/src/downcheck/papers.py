"""Reads the made-up papers. Every figure keeps the line it was read from."""
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent / "papers"


@dataclass(frozen=True)
class Line:
    paper: str
    owner: str
    number: int
    text: str


@dataclass(frozen=True)
class Figure:
    hours: float
    dated: date
    line: Line


@dataclass(frozen=True)
class Subcontractors:
    dated: date
    firms: tuple[tuple[str, Line], ...]


@dataclass
class Book:
    services: list[dict]
    suppliers: dict[str, dict]
    candidates: dict[str, list[str]]
    lists: dict[str, Subcontractors]
    claims: dict[str, Figure]
    tests: dict[str, Figure]
    texts: dict[str, list[dict]]


def firm_key(name: str) -> str:
    words = re.sub(r"\([^)]*\)|[^a-z ]", " ", name.lower().replace("centre", "center")).split()
    return " ".join(w for w in words if w not in {"ltd", "llc", "inc", "co", "limited"})


def _slug(name: str) -> str:
    return name.split()[0].lower()


def _dated(lines: list[str]) -> date:
    return next(date.fromisoformat(line.split(":", 1)[1].strip()) for line in lines if line.startswith("Dated:"))


def _figure(folder: Path, file: str, paper: str, owner: str, pattern: str) -> Figure | None:
    path = folder / file
    if not path.is_file():
        return None
    lines = path.read_text().splitlines()
    for number, text in enumerate(lines, 1):
        found = re.search(pattern, text)
        if found:
            return Figure(float(found[1]), _dated(lines), Line(paper, owner, number, text))
    return None


def _subcontractors(folder: Path, owner: str) -> Subcontractors | None:
    path = folder / "subcontractors.txt"
    if not path.is_file():
        return None
    lines = path.read_text().splitlines()
    firms = tuple(
        (text.split(":", 1)[1].strip(), Line("List of subcontractors", owner, number, text))
        for number, text in enumerate(lines, 1)
        if text.startswith("Data center:")
    )
    return Subcontractors(_dated(lines), firms)


def load(root: Path = ROOT) -> Book:
    services, suppliers, candidates = [], {}, {}
    plan = (root / "bank-plan.txt").read_text().splitlines()
    for number, text in enumerate(plan, 1):
        kind, _, rest = text.partition(": ")
        parts = [p.strip() for p in rest.split("|")]
        fields = dict(p.split(": ", 1) for p in parts[1:])
        if kind == "Service":
            needs = [re.fullmatch(r"(.+) after (\d+) h", n.strip()).groups() for n in fields["needs"].split(";")]
            services.append(
                {"name": parts[0], "limit": float(fields["without it"].split()[0]), "needs": [(n, float(h)) for n, h in needs]}
            )
        elif kind == "Supplier":
            suppliers[parts[0]] = {
                "job": fields["job"],
                "plan": float(fields["back in"].split()[0]),
                "second": None if fields["second"] == "none" else fields["second"],
                "owner": fields["owner"],
                "line": Line("The bank's plan", "Bank", number, text),
            }
        elif kind == "Candidate":
            candidates.setdefault(fields["could stand in for"], []).append(parts[0])

    book = Book(services, suppliers, candidates, {}, {}, {}, {})
    standbys = [s["second"] for s in suppliers.values() if s["second"] and s["second"] not in suppliers]
    for name in [*suppliers, *standbys, *(c for group in candidates.values() for c in group)]:
        folder = root / _slug(name)
        listed = _subcontractors(folder, name)
        if listed:
            book.lists[name] = listed
        claim = _figure(folder, "statement.txt", "Continuity statement", name, r"back in ([\d.]+) hours")
        if claim:
            book.claims[name] = claim
        tested = _figure(folder, "test-report.txt", "Recovery test report", name, r"restored after ([\d.]+) hours")
        if tested:
            book.tests[name] = tested
        book.texts[name] = [{"file": p.stem.replace("-", " "), "lines": p.read_text().splitlines()} for p in sorted(folder.glob("*.txt"))]
    book.texts["The bank"] = [{"file": "continuity plan", "lines": plan}]
    return book
