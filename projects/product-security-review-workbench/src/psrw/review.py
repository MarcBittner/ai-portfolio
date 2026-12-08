"""Design-document threat modeling: code finds surfaces, gaps and the review tier."""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

DATA = Path(__file__).parent / "data"
THREATS: list[dict] = json.loads((DATA / "threats.json").read_text())
BY_ID = {t["id"]: t for t in THREATS}
PAVED = {t["cls"]: t["paved_road"] for t in THREATS}

EXTERNAL = re.compile(r"partner|customer|public|external|broker|carrier|forwarder|shipper|third[- ]party|portal|guest|anyone with", re.I)
SENSITIVE = re.compile(r"pii|passport|tax id|eori|bank|payment|payout|customs value|rates?\b|invoice|personal|consignee", re.I)
SEVERITY_POINTS = {"high": 6, "medium": 3}


@dataclass
class Finding:
    id: str
    title: str
    cls: str
    stride: str
    severity: str
    status: str
    trigger: str
    control: str
    paved_road: str
    note: str

    def public(self) -> dict:
        return self.__dict__.copy()


@dataclass
class Review:
    text: str
    findings: list[Finding] = field(default_factory=list)
    external: bool = False
    sensitive: bool = False
    score: int = 0
    tier: str = ""
    tier_reason: str = ""

    @property
    def gaps(self) -> list[Finding]:
        return [f for f in self.findings if f.status == "gap"]

    def public(self) -> dict:
        return {"external": self.external, "sensitive": self.sensitive, "score": self.score, "tier": self.tier,
                "tier_reason": self.tier_reason, "findings": [f.public() for f in self.findings]}


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _first(patterns: list[str], sents: list[str]) -> str:
    for s in sents:
        low = s.lower()
        if any(re.search(p, low) for p in patterns):
            return s
    return ""


def review(text: str) -> Review:
    sents = sentences(text)
    out = Review(text=text)
    out.external = bool(EXTERNAL.search(text))
    out.sensitive = bool(SENSITIVE.search(text))
    for t in THREATS:
        trig = _first(t["triggers"], sents)
        if not trig:
            continue
        ctrl = _first(t["controls"], sents)
        out.findings.append(Finding(t["id"], t["title"], t["cls"], t["stride"], t["severity"],
                                    "addressed" if ctrl else "gap", trig, ctrl, t["paved_road"], t["note"]))
    exposure = (2 if out.external else 0) + (2 if out.sensitive else 0)
    out.score = sum(SEVERITY_POINTS[f.severity] + exposure for f in out.gaps)
    high_gaps = [f for f in out.gaps if f.severity == "high"]
    if high_gaps and out.external:
        out.tier, out.tier_reason = "Tier 1: staff-led review", "high-severity gap on a surface that partners or the public can reach"
    elif out.score >= 12:
        out.tier, out.tier_reason = "Tier 1: staff-led review", "combined gap score is 12 or more"
    elif out.gaps:
        out.tier, out.tier_reason = "Tier 2: champion review", "gaps remain but none is both high-severity and externally reachable"
    else:
        out.tier, out.tier_reason = "Tier 3: self-serve checklist", "every triggered threat has a stated control"
    return out


NARRATE_SYSTEM = ("You are a product security reviewer writing to an engineering lead. Write 3 short sentences. "
                  "Name the most important open gaps using their ids in square brackets, e.g. [T01]. "
                  "Use only the ids given. Do not write any other numbers.")


def build_prompt(r: Review) -> tuple[str, str]:
    lines = [f"[{f.id}] {f.title} (severity {f.severity}); paved road: {f.paved_road}" for f in r.gaps[:4]]
    return NARRATE_SYSTEM, f"Review tier: {r.tier}.\nOpen gaps:\n" + "\n".join(lines) + "\nWrite the summary."


def verify_narration(text: str, r: Review) -> tuple[bool, str]:
    allowed = {f.id for f in r.gaps}
    cited = set(re.findall(r"\[(T\d{2})\]", text))
    if not cited:
        return False, "cites no gap id"
    bad = cited - allowed
    if bad:
        return False, f"cites ids that are not open gaps: {', '.join(sorted(bad))}"
    stripped = re.sub(r"\[T\d{2}\]", "", text)
    if re.search(r"\d", stripped):
        return False, "states a number the code did not compute"
    return True, "all cited ids are open gaps; no uncomputed numbers"


def fallback_summary(r: Review) -> str:
    if not r.gaps:
        return "No open gaps: every triggered threat has a stated control."
    top = sorted(r.gaps, key=lambda f: (f.severity != "high", f.id))[:3]
    return f"{r.tier}. Push back first on " + "; ".join(f"[{f.id}] {f.title.lower()}" for f in top) + "."
