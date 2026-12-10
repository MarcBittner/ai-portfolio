"""Design review: code finds the OWASP surfaces in a design text, which lack a stated control, and when they are due."""
import json
import re
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
THREATS: list[dict] = json.loads((DATA / "threats.json").read_text())
DESIGNS: list[dict] = json.loads((DATA / "designs.json").read_text())
DUE_DAYS = {"high": 7, "medium": 30}
NEGATED = re.compile(r"\b(no|not|without|never)\b[^,.;]{0,25}$", re.I)


def sentences(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if p.strip()]


def _first(patterns: list[str], sents: list[str], skip_negated: bool = False) -> str:
    for s in sents:
        low = s.lower()
        for p in patterns:
            for m in re.finditer(p, low):
                # "no rate limit" must not count as a stated control
                if not (skip_negated and NEGATED.search(low[: m.start()])):
                    return s
    return ""


def review(text: str) -> dict:
    sents = sentences(text)
    findings = []
    for t in THREATS:
        trigger = _first(t["triggers"], sents)
        if not trigger:
            continue
        control = _first(t["controls"], sents, skip_negated=True)
        findings.append({k: t[k] for k in ("id", "family", "owasp", "severity", "title", "fix", "detect", "note")}
                        | {"status": "addressed" if control else "gap", "trigger": trigger, "control": control})
    findings.sort(key=lambda f: (f["status"] != "gap", f["severity"] != "high", f["id"]))
    gaps = [f for f in findings if f["status"] == "gap"]
    high = sum(f["severity"] == "high" for f in gaps)
    if high:
        verdict = "Hold the release: a high-severity gap is open"
    elif gaps:
        verdict = "Ship with tickets: only medium gaps are open"
    else:
        verdict = "Ship: every triggered risk has a stated control" if findings else "No known risk pattern found"
    return {"verdict": verdict, "findings": findings, "open": len(gaps), "high": high,
            "web": sum(f["family"] == "web" for f in gaps), "ai": sum(f["family"] == "ai" for f in gaps)}


def risk_report(today: date) -> dict:
    """Weekly register: every open gap across the sample designs, grouped by risk, with a remediation date."""
    rows: dict[str, dict] = {}
    for d in DESIGNS:
        for f in review(d["text"])["findings"]:
            if f["status"] != "gap":
                continue
            row = rows.setdefault(f["id"], {k: f[k] for k in ("id", "owasp", "severity", "title", "fix", "detect")}
                                  | {"designs": [], "due": (today + timedelta(days=DUE_DAYS[f["severity"]])).isoformat()})
            row["designs"].append(d["title"])
    ordered = sorted(rows.values(), key=lambda r: (r["severity"] != "high", -len(r["designs"]), r["id"]))
    return {"date": today.isoformat(), "rows": ordered, "high": sum(r["severity"] == "high" for r in ordered),
            "due_days": DUE_DAYS}


NARRATE_SYSTEM = ("You are a security engineer writing to a product team. Write 3 short sentences about what to fix "
                  "first. Name risks by their ids in square brackets, e.g. [T01]. Use only the ids given. "
                  "Do not write any other numbers.")


def build_prompt(r: dict) -> tuple[str, str]:
    lines = [f"[{f['id']}] {f['title']} (severity {f['severity']})" for f in r["findings"] if f["status"] == "gap"][:4]
    return NARRATE_SYSTEM, f"Verdict: {r['verdict']}.\nOpen gaps:\n" + "\n".join(lines) + "\nWrite the note."


def verify_narration(text: str, r: dict) -> tuple[bool, str]:
    allowed = {f["id"] for f in r["findings"] if f["status"] == "gap"}
    cited = set(re.findall(r"\[(T\d{2})\]", text))
    if not cited:
        return False, "cites no finding id"
    if cited - allowed:
        return False, f"cites ids that are not open gaps: {', '.join(sorted(cited - allowed))}"
    if re.search(r"\d", re.sub(r"\[T\d{2}\]", "", text)):
        return False, "states a number the code did not compute"
    return True, "every cited id is an open gap; no invented numbers"


def fallback_summary(r: dict) -> str:
    gaps = [f for f in r["findings"] if f["status"] == "gap"]
    if not gaps:
        return "Nothing to fix before release."
    return "Fix first: " + "; ".join(f"[{f['id']}] {f['title'].lower()}" for f in gaps[:3]) + "."
