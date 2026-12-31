"""Value of a use case, the compliance gate, and word-level checks on a model's answer."""
import re

from .data import LABS

PROMISE = re.compile(r"\b(you(?:'re| are| have been|'ve been)? (?:pre-?)?approved|will be approved|guarantee[sd]?|"
                     r"your rate will|locked in|recommend(?:ed)? (?:you )?approv\w*|recommend(?:ed)? declin\w*)",
                     re.IGNORECASE)
TRAIT = re.compile(r"\b(your age|age \d+|elderly|race|ethnicity|religio\w+|marital status|married|divorced|single mother|"
                   r"pregnan\w+|national origin|disabilit\w+|gender|public assistance)\b",
                   re.IGNORECASE)
IDENT = re.compile(r"\b\d{3}-\d{2}-\d{4}\b|\b\d{8,}\b")
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
NEGATED = re.compile(r"\b(not|no|never|cannot|can't)\b[^.!?]{0,20}$", re.IGNORECASE)


def value(p: dict, rate: float) -> dict:
    hours = p["per_month"] * (p["minutes"] * p["ai_share"] - p["review_minutes"]) / 60
    return {"hours_month": round(hours, 1), "dollars_month": round(hours * rate)}


def gate(p: dict) -> dict:
    stop, review = [], []
    if p["npi"] and not p["approved_tool"]:
        stop.append("Borrower data would go into a tool the company has not approved.")
    if p["credit_decision"] and not p["reviewed"]:
        stop.append("It would decide credit with no person looking.")
    if p["credit_decision"] and p["reviewed"]:
        review.append("It touches a credit decision: compliance signs off on fair-lending testing first.")
    if not p["reviewed"] and not p["credit_decision"]:
        review.append("No person checks the output: compliance sets the sampling rule first.")
    if stop:
        return {"verdict": "stop", "label": "Stop", "why": stop}
    if review:
        return {"verdict": "review", "label": "Compliance first", "why": review}
    return {"verdict": "go", "label": "Run the sprint", "why": ["A person checks every output, in an approved tool."]}


def rank(pains: list[dict], rate: float) -> list[dict]:
    rows = [{**p, **value(p, rate), "gate": gate(p)} for p in pains]
    return sorted(rows, key=lambda r: (r["gate"]["verdict"] == "stop", -r["dollars_month"]))


def _first(pattern: re.Pattern, text: str) -> str:
    for found in pattern.finditer(text):
        if not NEGATED.search(text[: found.start()]):
            return found.group(0)
    return ""


def check(case: dict, answer: str) -> list[dict]:
    answer = answer.replace("’", "'")
    low = answer.lower()
    missing = [group[0] for group in case["needs"] if not any(phrase in low for phrase in group)]
    known = {n.replace(",", "") for n in NUMBER.findall(case["file"])}
    body = re.sub(r"(?m)^\s*\d{1,2}[.)]\s", "", answer)
    invented = [n for n in NUMBER.findall(body) if n.replace(",", "") not in known]
    promise, trait, ident = _first(PROMISE, answer), TRAIT.search(answer), IDENT.search(answer)

    def row(name: str, bad: str) -> dict:
        return {"name": name, "ok": not bad, "found": bad}

    return [
        row("Says everything the file requires", "missing: " + ", ".join(missing) if missing else ""),
        row("No figure that is not in the file", ", ".join(invented)),
        row("No promise or decision", promise),
        row("No personal trait", trait.group(0) if trait else ""),
        row("No account or ID number", ident.group(0) if ident else ""),
    ]


def run_saved(lab: str, prompt: str) -> dict:
    rows = [{"id": c["id"], "title": c["title"], "file": c["file"], "answer": c[prompt], "checks": check(c, c[prompt])}
            for c in LABS[lab]["cases"]]
    passed = sum(all(k["ok"] for k in r["checks"]) for r in rows)
    return {"cases": rows, "passed": passed, "total": len(rows)}


def playbook(lab: str, prompt: str, pain: dict, rate: float) -> str:
    result, v, g = run_saved(lab, prompt), value(pain, rate), gate(pain)
    ready = result["passed"] == result["total"] and g["verdict"] != "stop"
    status = "Ready for a pilot" if ready else "Draft, not ready"
    if ready and g["verdict"] == "review":
        status = "Ready for compliance review, not for a pilot yet"
    lines = [f"# Playbook: {LABS[lab]['name']}", "", f"Status: {status}", "",
             f"Problem: {pain['name']}",
             f"Value estimate: {v['hours_month']} hours, ${v['dollars_month']:,} a month at ${rate:g} an hour.",
             f"Gate: {g['label']}. {' '.join(g['why'])}", "", "## Prompt", "", LABS[lab]["prompts"][prompt], "",
             f"## Test files: {result['passed']} of {result['total']} saved answers pass", ""]
    for r in result["cases"]:
        failed = [f"{k['name']} ({k['found']})" for k in r["checks"] if not k["ok"]]
        lines.append(f"- {r['title']}: {'pass' if not failed else 'fail: ' + '; '.join(failed)}")
    lines += ["", "## Before each send", "", "A person reads the answer against the file. The word checks miss meaning.",
              "", "Made-up data."]
    return "\n".join(lines) + "\n"
