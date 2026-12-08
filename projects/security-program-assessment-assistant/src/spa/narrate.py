"""Plain-English wording for the customer. Code computes every figure; the model only phrases them and the
result is rejected if it states a number or control id that was not in the facts it was given."""
from __future__ import annotations

import re

from spa import gateway
from spa.catalog import CONTROLS, FRAMEWORKS

SYSTEM = ("You are a security advisor writing to a non-technical company founder. Plain English, no jargon, no markdown. "
          "Use only the facts given. Do not add any number that is not in the facts.")


def summary_facts(a: dict) -> dict:
    h, items = a["headline"], a["plan"]["items"]
    first = [i for i in items if i["day"] <= 30][:3]
    return {
        "company": a["company"],
        "frameworks": {FRAMEWORKS[k]: v for k, v in
                       ((k, f"{v['claimed']}% claimed, {v['audit_ready']}% evidenced") for k, v in a["frameworks"].items())},
        "contradictions": h["contradictions"], "gaps": h["gaps"], "last_due_day": h["last_due_day"],
        "target_days": a["plan"]["target_days"],
        "first_actions": [(i["id"], CONTROLS[i["id"]]["title"], i["owner_name"], i["due"]) for i in first],
    }


def summary_prompt(facts: dict) -> str:
    fw = "; ".join(f"{k}: {v}" for k, v in facts["frameworks"].items())
    acts = "; ".join(f"{t} ({o}, by {d})" for _, t, o, d in facts["first_actions"])
    return (f"Company: {facts['company']}. Posture: {fw}. Controls where the intake answer disagrees with the config scan: "
            f"{facts['contradictions']}. Open gaps: {facts['gaps']}, all planned within {facts['last_due_day']} days "
            f"(target {facts['target_days']}). First actions: {acts}. "
            "Write three short sentences for the founder: where they stand, the biggest surprise, what happens first.")


def deterministic_summary(facts: dict) -> str:
    fw = ", ".join(f"{k} {v}" for k, v in facts["frameworks"].items())
    first = "; ".join(f"{t.lower()} ({o})" for _, t, o, _ in facts["first_actions"])
    return (f"{facts['company']} stands at {fw}. {facts['contradictions']} controls were described as in place but the "
            f"configuration says otherwise, and {facts['gaps']} gaps are planned over {facts['last_due_day']} days. "
            f"The first actions are: {first}.")


def allowed_numbers(facts: dict) -> set[str]:
    return set(re.findall(r"\d+", repr(facts)))


def check(text: str, facts_numbers: set[str], extra_ids: set[str] | None = None) -> tuple[bool, str]:
    text = (text or "").strip()
    if len(text) < 20:
        return False, "answer too short"
    prose = re.sub(r"(^|\n|\s)\d{1,2}[.)](?=\s)", " ", text)
    bad = sorted(set(re.findall(r"\d+", prose)) - facts_numbers)
    if bad:
        return False, f"states a number not in the facts: {', '.join(bad)}"
    ids = set(re.findall(r"\b[A-Z0-9]{2,6}-[A-Z0-9]{2,8}\b", text))
    unknown = sorted(i for i in ids if i not in CONTROLS and i not in (extra_ids or set()))
    if unknown:
        return False, f"cites an unknown control: {', '.join(unknown)}"
    return True, "figures and control ids match the facts"


def narrate_summary(a: dict, visitor: str = "") -> dict:
    facts = summary_facts(a)
    base = {"text": deterministic_summary(facts), "source": "deterministic", "note": "", "model": None}
    try:
        g = gateway.chat(SYSTEM, summary_prompt(facts), visitor, max_tokens=110)
    except RuntimeError as e:
        base["note"] = f"No model used: {e}. Showing the deterministic summary."
        return base
    base["model"] = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        base["note"] = "The gateway answered from its offline tier (no language model). Showing the deterministic summary."
        return base
    ok, why = check(g["text"], allowed_numbers(facts))
    base["model"] |= {"draft": g["text"], "verified": ok, "check": why}
    if ok:
        base |= {"text": g["text"].strip(), "source": f"model ({g['tier']})"}
    else:
        base["note"] = f"Model draft rejected: {why}. Showing the deterministic summary."
    return base


def explain_prompt(f: dict) -> str:
    return (f"Technical finding: {f['why']} Resource: {f['resource']}. Evidence: {f['evidence']}. "
            "In two short sentences, explain to a non-technical founder why this matters to a customer's security review.")


def explain_finding(f: dict, visitor: str = "") -> dict:
    base = {"text": f"{f['why']} A reviewer reading {f['file']} line {f['line']} would see: {f['evidence']}",
            "source": "deterministic", "note": "", "model": None}
    try:
        g = gateway.chat(SYSTEM, explain_prompt(f), visitor, max_tokens=60)
    except RuntimeError as e:
        base["note"] = f"No model used: {e}."
        return base
    base["model"] = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        base["note"] = "The gateway answered from its offline tier (no language model)."
        return base
    ok, why = check(g["text"], set(re.findall(r"\d+", repr(f))))
    base["model"] |= {"draft": g["text"], "verified": ok, "check": why}
    if ok:
        base |= {"text": g["text"].strip(), "source": f"model ({g['tier']})"}
    else:
        base["note"] = f"Model draft rejected: {why}."
    return base
