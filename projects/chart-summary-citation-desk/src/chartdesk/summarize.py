import re

from chartdesk import charts

SECTIONS = {"problems": "Problems", "medications": "Current medications", "allergies": "Allergies",
            "results": "Latest results", "followups": "Open follow-ups"}
DRUGS = ["metformin", "lisinopril", "losartan", "atorvastatin", "albuterol", "fluticasone", "omeprazole",
         "ibuprofen", "apixaban", "levothyroxine", "warfarin", "amlodipine", "insulin"]
PROBLEMS = ["type 2 diabetes", "hypertension", "asthma", "gerd", "atrial fibrillation", "hypothyroidism",
            "breast cancer", "coronary disease", "kidney disease", "depression"]
TESTS = ["a1c", "ldl", "tsh", "egfr", "blood pressure"]
FOLLOWUPS = ["eye exam", "repeat a1c", "spirometry", "mammogram", "cardiology"]
ALLERGENS = ["penicillin", "sulfa drugs", "latex"]
VERSIONS = {"v1": "v1: lists every mention", "v2": "v2: reads stops, family history, negation"}

FAMILY = re.compile(r"\b(mother|father|sister|brother|grand\w+)\b", re.I)
NEGATED = re.compile(r"\b(no history of|denies|ruled out|negative for)\b", re.I)
STOP = re.compile(r"\b(stopped|discontinued)\b", re.I)
PRESCRIBE = re.compile(r"\b(started|continue|continued|increased|refilled)\b", re.I)


def _has(term: str, text: str) -> bool:
    return re.search(rf"\b{re.escape(term)}\b", text, re.I) is not None


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=\.)\s+", text) if s]


def stopped_on(drug: str, chart: list[dict], after: int = -1) -> dict | None:
    """The line that stops a drug, unless a later line restarts it."""
    hit = None
    for i, ln in enumerate(chart):
        for s in _sentences(ln["text"]):
            if i <= after or not _has(drug, s):
                continue
            if STOP.search(s):
                hit = ln
            elif PRESCRIBE.search(s):
                hit = None
    return hit


def _claim(section: str, term: str, text: str, *cites: str) -> dict:
    return {"section": section, "term": term, "text": text, "cites": list(cites)}


def summarize(pid: str, version: str = "v2") -> list[dict]:
    chart, found = charts.lines(pid), {}
    careful = version != "v1"
    for i, ln in enumerate(chart):
        for s in _sentences(ln["text"]):
            if careful and (FAMILY.search(s) or NEGATED.search(s)):
                pass
            else:
                for p in PROBLEMS:
                    if _has(p, s):
                        found[("problems", p)] = _claim("problems", p, p.upper() if p == "gerd" else p.capitalize(), ln["id"])
            for d in DRUGS:
                if not _has(d, s):
                    continue
                if careful and STOP.search(s):
                    found.pop(("medications", d), None)
                elif not careful or PRESCRIBE.search(s):
                    dose = re.search(rf"{d}(?: to)? (\d+ (?:mg|mcg))", s, re.I)
                    found[("medications", d)] = _claim(
                        "medications", d, f"{d.capitalize()} {dose.group(1)}" if dose else d.capitalize(), ln["id"])
        m = re.search(r"Allergy: ([\w ]+?) \((\w+)\)", ln["text"])
        if m:
            found[("allergies", m.group(1).lower())] = _claim(
                "allergies", m.group(1).lower(), f"{m.group(1).capitalize()}: {m.group(2)}", ln["id"])
        if ln["source"] == "Lab":
            for t in TESTS:
                if _has(t, ln["text"]):
                    found[("results", t)] = _claim("results", t, f"{ln['text'].rstrip('.')} on {ln['date']}", ln["id"])
        if ln["text"].startswith("Plan:"):
            for f in FOLLOWUPS:
                if not _has(f, ln["text"]):
                    continue
                done = careful and any(_closes(f, later) for later in chart[i + 1:])
                if not done:
                    found[("followups", f)] = _claim("followups", f, f"{f.capitalize()} (planned {ln['date']})", ln["id"])
    order = list(SECTIONS)
    return sorted(found.values(), key=lambda c: order.index(c["section"]))


def _closes(item: str, ln: dict) -> bool:
    if item == "repeat a1c":
        return ln["source"] == "Lab" and _has("a1c", ln["text"])
    return _has(item, ln["text"]) and "completed" in ln["text"].lower()
