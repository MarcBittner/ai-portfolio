import re

from aedm.engine import BY_ID

NOTE_SYSTEM = ("You help a GRC analyst write a short note to a control owner. Reply with exactly two short sentences and nothing else. "
               "Sentence 1 says what drifted and what caused it, naming the cause and citing control ids in square brackets. "
               "Sentence 2 says which team should fix it. Do not repeat the input. "
               "Example: Two buckets lost encryption after the storage rollout CHG-418 [C03]. Platform should re-apply the module settings.")
REQ_SYSTEM = ("You answer an auditor's evidence request for a compliance team. Use only the facts given. "
              "Reply with exactly two short sentences, cite control ids in square brackets, and state any failure or expiry plainly. "
              "Never use the words all, every, fully or always.")
LABELS = ("Control [", "Facts:", "Request:", "Owner:", "Failed:")
OVERSTATE = ("all", "every", "fully", "always")


def note_prompt(c: dict) -> tuple[str, str]:
    lines = [f"[{f['control']}] {BY_ID[f['control']]['title']}: {f['resource']} (observed {f['observed']}, open {f['open_days']} days)" for f in c["findings"]]
    cause = c["change"] or "no linked change"
    return NOTE_SYSTEM, f"Cause: {cause} ({c['cause']}). Team: {c['team']}.\nFailed:\n" + "\n".join(lines) + "\nYour two sentences:"


def request_prompt(plan: dict, question: str) -> tuple[str, str]:
    return REQ_SYSTEM, f"Request: {question}\nFacts:\n" + "\n".join(plan["facts"]) + "\nYour two sentences:"


def _common(text: str, context: str, known: set[str]) -> tuple[bool, str]:
    if any(label in text for label in LABELS):
        return False, "repeats the input instead of drafting"
    for num in re.findall(r"\d+", text):
        if num not in context:
            return False, f"figure {num} is not in the facts"
    cited = set(re.findall(r"\[(C\d{2})\]", text))
    if not cited:
        return False, "cites no control id"
    if cited - known:
        return False, f"cites {sorted(cited - known)[0]}, which is not in the facts"
    if len(text.split()) > 80:
        return False, "too long"
    return True, ""


def verify_note(text: str, c: dict) -> tuple[bool, str]:
    context = note_prompt(c)[1]
    ok, why = _common(text, context, set(c["controls"]))
    if not ok:
        return False, why
    anchor = c["change"] or c["findings"][0]["resource"]
    if anchor not in text:
        return False, f"does not name {anchor}"
    return True, "cites only controls in the facts; names the cause; every figure is in the findings"


def verify_answer(text: str, plan: dict) -> tuple[bool, str]:
    context = " ".join(plan["facts"])
    ok, why = _common(text, context, set(plan["tests"]))
    if not ok:
        return False, why
    toks = set(re.findall(r"[a-z]+", text.lower()))
    if toks & set(OVERSTATE):
        return False, "overstates (uses all/every/fully/always)"
    if any("failing" in x for x in plan["facts"]) and not toks & {"fail", "fails", "failing", "failed", "not", "gap", "gaps"}:
        return False, "leaves out a failing result"
    if any("expiring" in x for x in plan["facts"]) and not toks & {"expiring", "expires", "expire", "days"}:
        return False, "leaves out an expiring item"
    return True, "cites only controls in the facts; figures match; no overstatement; failures and expiries stated"
