"""The texts, the saved readings of them, and the check that every quote stands where it claims."""
import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"

BROADER = {
    "cobol_rehosting": "mainframe_to_cloud_migration",
    "mainframe_to_cloud_migration": "cloud_migration",
    "benefits_data_conversion": "data_conversion",
    "screen_reader_testing": "accessibility_testing",
    "accessibility_testing": "software_testing",
}
KINDS = set(BROADER) | set(BROADER.values()) | {
    "authorization_to_operate", "security_assessment", "help_desk_operations", "disaster_recovery",
    "data_warehouse_build", "identity_access_management", "devops_pipeline", "cloud_operations",
    "user_training", "records_management", "network_operations", "data_analytics", "proposal_writing",
    "solicitation_drafting", "air_operations_planning", "program_management", "software_development",
    "contract_management", "business_analysis", "database_administration", "systems_analysis",
}
PARTS = {"led", "did", "supported", "reviewed"}
OUTCOMES = {"completed", "granted", "not_granted", "lost", "by_contractor", "ongoing", "not_stated"}
SECTORS = {"health", "defense", "finance", "transport", "land", "education"}
AMENDED = {1: "a1", 2: "a2"}


def place(text: str, quote) -> tuple[int, int] | None:
    """The exact place of a quote, or None when it does not stand there letter by letter."""
    if not isinstance(quote, str) or not quote.strip():
        return None
    start = text.find(quote)
    return None if start < 0 else (start, start + len(quote))


def sentences(text: str):
    for line in re.finditer(r"[^\n]+", text):
        start = line.start()
        for gap in re.finditer(r"(?<=[.!?])\s+(?=[A-Z])", line.group()):
            yield start, line.start() + gap.start()
            start = line.start() + gap.end()
        yield start, line.end()


def _json(path: Path):
    text = path.read_text().strip()
    # A reader may wrap its answer in a code fence; the file is kept as it came.
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    return json.loads(text)


def _clean_requirement(raw: dict) -> dict | None:
    if raw.get("kind") not in KINDS:
        return None
    parts = [p for p in raw.get("parts") or [] if p in PARTS]
    impact = [i for i in raw.get("impact") or [] if i in ("high", "moderate", "low")]
    return {
        "number": int(raw["number"]), "section": str(raw.get("section", "")), "title": str(raw["title"]),
        "plain": str(raw["plain"]), "quote": raw["quote"], "kind": raw["kind"], "parts": parts or ["led"],
        "impact": impact or None, "sector": raw.get("sector") if raw.get("sector") in SECTORS else None,
        "outcome": raw.get("outcome") if raw.get("outcome") in ("completed", "granted") else None,
        **{k: int(raw[k]) if raw.get(k) else None for k in ("within_years", "min_users", "min_years")},
    }


class Corpus:
    def __init__(self, data: Path = DATA):
        self.raw = {p.stem: p.read_text() for p in sorted((data / "solicitations").glob("*.txt"))}
        self.solicitations = sorted(k for k in self.raw if k.startswith("s"))
        self.agencies = _json(data / "agencies.json")
        self.people = _json(data / "network.json")["people"]
        self.jobs = {j["id"]: {**j, "person": p["id"]} for p in self.people for j in p["jobs"]}
        self.names = {p["id"]: p["name"] for p in self.people}
        self.reading = _json(data / "read" / "solicitations.json")
        self.facts: dict[str, list[dict]] = {}
        self.thrown_out = 0
        for path in sorted((data / "read").glob("jobs_*.json")):
            for entry in _json(path):
                self._take(entry)

    def _take(self, entry: dict):
        job = self.jobs.get(entry.get("job"))
        if not job:
            return
        for fact in entry.get("facts", []):
            span = place(job["text"], fact.get("quote"))
            if not span or fact.get("kind") not in KINDS or fact.get("part") not in PARTS:
                self.thrown_out += 1
                continue
            users = fact.get("users")
            self.facts.setdefault(job["id"], []).append({
                "kind": fact["kind"], "part": fact["part"], "quote": fact["quote"], "span": span,
                "outcome": fact.get("outcome") if fact.get("outcome") in OUTCOMES else "not_stated",
                "impact": fact.get("impact") if fact.get("impact") in ("high", "moderate", "low") else None,
                "users": int(users) if isinstance(users, (int, float)) else None,
            })

    def _amendment(self, sol: str, amendment: int) -> dict | None:
        for a in self.reading.get("amendments", []):
            if a.get("solicitation") == sol and int(a.get("amendment", 0)) == amendment:
                return a
        return None

    def change(self, sol: str, amendment: int) -> dict | None:
        """The old and new words, read from the amendment's own text and not from the reader."""
        if sol != "s1" or amendment not in AMENDED:
            return None
        text = self.raw[AMENDED[amendment]]
        old = re.search(r"^REPLACE: (.+)$", text, re.M).group(1).strip()
        new = re.search(r"^WITH: (.+)$", text, re.M).group(1).strip()
        return {"old": old, "new": new}

    def text(self, sol: str, amendment: int = 0) -> str:
        change = self.change(sol, amendment)
        return self.raw[sol].replace(change["old"], change["new"]) if change else self.raw[sol]

    def requirements(self, sol: str, amendment: int = 0) -> list[dict]:
        found = {r["number"]: r for r in map(_clean_requirement, (
            x for x in self.reading["requirements"] if x.get("solicitation") == sol)) if r}
        amended = self._amendment(sol, amendment)
        if amended and self.change(sol, amendment):
            new = _clean_requirement(amended["requirement"])
            if new:
                found[new["number"]] = new
        text = self.text(sol, amendment)
        out = []
        for number in sorted(found):
            span = place(text, found[number]["quote"])
            if span:
                out.append({**found[number], "span": span})
        return out

    def header(self, sol: str) -> dict:
        text = self.raw[sol]
        issued = re.search(r"^Issued by: ([^,]+), (.+)$", text, re.M)
        due = re.search(r"^Proposals due: (\w+) (\d+), (\d{4})$", text, re.M)
        month = "January February March April May June July August September October November December"
        return {
            "number": re.search(r"^REQUEST FOR PROPOSALS (\S+)", text).group(1),
            "office": issued.group(1), "department": issued.group(2),
            "title": re.search(r"^Title: (.+)$", text, re.M).group(1),
            "due": f"{due.group(1)} {due.group(2)}, {due.group(3)}",
            "due_month": f"{due.group(3)}-{month.split().index(due.group(1)) + 1:02d}",
        }

    def accounted(self, sol: str) -> list[tuple[int, int]]:
        text = self.raw[sol]
        quotes = [r.get("quote") for r in self.reading["requirements"] if r.get("solicitation") == sol]
        quotes += [o.get("quote") for o in self.reading.get("other_sentences", []) if o.get("solicitation") == sol]
        return [span for span in (place(text, q) for q in quotes) if span]

    def unaccounted(self, sol: str) -> list[str]:
        """Sentences with a duty word that the reading put on neither list."""
        text, taken = self.raw[sol], self.accounted(sol)
        return [
            text[a:b] for a, b in sentences(text)
            if re.search(r"\b(shall|must|at a minimum)\b", text[a:b], re.I)
            and not any(a < end and start < b for start, end in taken)
        ]


@lru_cache(maxsize=1)
def corpus() -> Corpus:
    return Corpus()
