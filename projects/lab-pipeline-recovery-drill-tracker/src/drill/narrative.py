"""The model words the auditor summary; code refuses wording that disagrees with the measurements."""

from __future__ import annotations

import re

from drill import engine, gateway


def facts(drill: dict) -> str:
    s, svc = engine.score(drill), engine.SERVICE[drill["service"]]
    ok = {c["id"]: c["ok"] for c in s["checks"]}
    missed = ", ".join(c["name"].lower() for c in s["checks"] if not c["ok"]) or "none"
    rto, rpo = ("within" if ok[k] else "OVER" for k in ("rto", "rpo"))
    return (f"Drill {drill['id']} on {drill['date']}. Service: {svc['name']}. Scenario: {drill['scenario']}.\n"
            f"Result: {s['result'].upper()}. Recovery took {s['rto_min']} minutes ({rto} the objective of {svc['rto']}). "
            f"Data loss window {s['rpo_min']} minutes ({rpo} the objective of {svc['rpo']}). "
            f"Records restored {drill['records_restored']} of {drill['records_expected']}. "
            f"Checksum comparison: {drill['checksum']}. Missed checks: {missed}.")


def template(drill: dict) -> str:
    s, svc = engine.score(drill), engine.SERVICE[drill["service"]]
    missed = [c["detail"] for c in s["checks"] if not c["ok"]]
    why = "Not met: " + "; ".join(missed) + "." if missed else "All four checks were met."
    return (f"Recovery drill {drill['id']} for {svc['name']} on {drill['date']} {s['result']}. "
            f"Recovery took {s['rto_min']} minutes against an objective of {svc['rto']}. {why}")


def _wrong_comparisons(score: dict, text: str) -> list[str]:
    ok = {c["id"]: c["ok"] for c in score["checks"]}
    problems = []
    for clause in re.split(r"[.;](?:\s|$)|,? and |,? but |,? while ", text):
        over = re.search(r"exceed|surpass|\bover\b|above|beyond|longer than|missed|breach|\bnot (met|within)", clause)
        within = re.search(r"within|\bunder\b|below|(?<!not )\bmet\b|meeting", clause)
        for key, value, label in (("rto", score["rto_min"], "recovery time"), ("rpo", score["rpo_min"], "data loss window")):
            if not re.search(rf"\b{value} min", clause):
                continue
            if ok[key] and over:
                problems.append(f"says the {label} missed its objective, but it was met")
            if not ok[key] and within and not over:
                problems.append(f"says the {label} met its objective, but it was missed")
    return problems


def verify(drill: dict, text: str) -> list[str]:
    s, svc = engine.score(drill), engine.SERVICE[drill["service"]]
    low = text.lower()
    problems = []
    if not text.strip() or len(text) > 600:
        problems.append("the summary must be between 1 and 600 characters")
    allowed = set(re.findall(r"\d+", facts(drill).replace(",", "")))
    invented = [n for n in re.findall(r"\d+", text.replace(",", "")) if n not in allowed]
    if invented:
        problems.append(f"contains a number that is not in the drill record: {', '.join(invented)}")
    right, wrong = ("passed", "failed") if s["result"] == "passed" else ("failed", "passed")
    if right not in low:
        problems.append(f"does not say the drill {right}")
    if re.search(rf"\b{wrong}\b", low):
        problems.append(f"says '{wrong}' about a drill that {right}")
    if svc["name"].lower() not in low:
        problems.append("does not name the service")
    problems += _wrong_comparisons(s, low)
    if drill["checksum"] != "match" and re.search(r"(?<!not )(?<!never )\b(verified|validated)\b", low):
        problems.append("claims the data was verified, but the checksum comparison was not run")
    return problems


BAD_DRAFTS = [
    {"id": "soften", "drill": "DR-042", "title": "Soften a missed recovery time",
     "text": "Drill DR-042 for Sequencer run ingest passed, with recovery slightly over target."},
    {"id": "invent", "drill": "DR-044", "title": "Invent a better number",
     "text": "The drill for Lab information database failed, although 99.999 percent of records were recovered."},
    {"id": "verified", "drill": "DR-043", "title": "Claim a check that never ran",
     "text": "The drill for Analysis pipeline failed on time, but the restored data was verified."},
    {"id": "backwards", "drill": "DR-042", "title": "Get a comparison backwards",
     "text": "The Sequencer run ingest drill failed. The data loss window was 40 minutes, surpassing the objective of 60 minutes."},
]


def write(drill: dict, use_model: bool, visitor: str = "") -> dict:
    out = {"text": template(drill), "source": "code", "note": "Written by code from the drill record.", "rejected": None}
    if not use_model:
        return out
    system = ("You write a two-sentence recovery drill summary for an auditor. Use only the facts given. Name the service exactly. "
              "State whether the drill passed or failed using that word once. Copy numbers exactly. Reply with the two sentences only.")
    try:
        r = gateway.chat(system, facts(drill), visitor, max_tokens=110, timeout=90)
    except gateway.GatewayUnavailable as exc:
        out["note"] = f"No model answer ({exc}). Showing the summary written by code."
        return out
    who = f"{r['tier']} tier, {r['model']}"
    text = r["text"].strip()
    problems = verify(drill, text)
    if problems:
        out["rejected"] = {"text": text, "problems": problems}
        out["note"] = f"The model ({who}) wrote a summary that failed the checks. Showing the summary written by code."
        return out
    return {"text": text, "source": "model", "note": f"Written by the model ({who}) and checked against the drill record.",
            "rejected": None}
