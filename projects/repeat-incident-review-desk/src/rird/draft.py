import re

from rird.engine import BLAME, MECHANISMS

SYSTEM = ("You help an engineering manager write the decision line of a blameless postmortem. Use only the facts given. "
          "Reply with exactly two short sentences. First: what the review found, citing the earlier incident and action ids in square brackets. "
          "Second: one change the owning team makes, naming a mechanism such as an alert, canary, limit, check or review. "
          "No blame of people, no new numbers. Example: The queue stall repeats [P00] because the alert [A00] was never verified. "
          "Platform adds the alert and a staging test that proves it fires.")

ID = re.compile(r"\b[APN]\d+b?\b")


def refs(a: dict) -> list[dict]:
    return [r for f in a["factors"] for r in f["priors"] if r["action"]]


def allowed_ids(a: dict) -> set[str]:
    return {a["id"]} | {r["incident"] for r in refs(a)} | {r["action"] for r in refs(a)}


def facts(a: dict) -> str:
    if a["verdict"] == "NEW":
        return f"{a['id']} ({a['title']}) is a new failure mode: no earlier incident shares its factors ({', '.join(f['label'] for f in a['factors'])})."
    parts = []
    for f in a["factors"]:
        for r in f["priors"]:
            if r["action"]:
                late = f", {r['late_days']} days late" if r["late_days"] else ""
                parts.append(f"{f['label']}: {r['incident']} action {r['action']} ({r['text']}) was {r['status']}{late}")
            else:
                parts.append(f"{f['label']}: {r['incident']} {r['text']}")
    return f"{a['id']} ({a['title']}), {a['meaning'].split(':')[0].lower()}. " + "; ".join(parts) + "."


def prompt(a: dict) -> tuple[str, str]:
    f = _focus(a)
    brief = (f"{f['incident']} action {f['action']} ({f['text']}) was {f['status']}"
             + (f", {f['late_days']} days late" if f["late_days"] else "")) if f else "no earlier incident shares its factors"
    cite = f"Cite exactly [{f['incident']}] and [{f['action']}], not [{a['id']}]." if f else "Cite no ids."
    return SYSTEM, f"Owning team: {a['team']}. Incident {a['id']}: {a['title']}. {a['meaning'].split(':')[0]}. Fact: {brief}.\n{cite}\nYour two sentences:"


def _focus(a: dict) -> dict | None:
    bad = [r for f in a["factors"] for r in f["unverified"] if r["action"]]
    if bad:
        return max(bad, key=lambda r: r["late_days"])
    ok = refs(a)
    return ok[-1] if ok else None


def verify(text: str, a: dict) -> tuple[bool, str]:
    low = text.lower()
    for w in BLAME:
        if w in low:
            return False, f"blames people ('{w}')"
    stray = [i for i in ID.findall(text) if i not in allowed_ids(a)]
    if stray:
        return False, f"cites {stray[0]}, which is not in the facts"
    plain = ID.sub("", text)
    ctx = facts(a) + a["id"]
    for n in re.findall(r"\d+(?:\.\d+)?", plain):
        if n not in ctx:
            return False, f"figure {n} is not in the facts"
    if a["team"].lower() not in low:
        return False, f"does not name the owning team ({a['team']})"
    if not any(re.search(rf"\b{m}\b", low) for m in MECHANISMS):
        return False, "names no mechanism for the change"
    if a["verdict"] == "NEW":
        if ID.findall(text.replace(a["id"], "")):
            return False, "cites an earlier incident or action for a new failure mode"
        if re.search(r"\b(repeat|again|recurr\w*)\b", low):
            return False, "calls a new failure mode a repeat"
        return True, ""
    f = _focus(a)
    if f and f["action"] not in text:
        return False, f"does not cite the action it turns on ({f['action']})"
    if f and f["incident"] not in text:
        return False, f"does not cite the earlier incident ({f['incident']})"
    if a["verdict"] == "RECURRENCE" and not re.search(r"\b(verif\w*|cover\w*|scope|check)\b", low):
        return False, "does not say why a verified fix did not hold"
    return True, ""
