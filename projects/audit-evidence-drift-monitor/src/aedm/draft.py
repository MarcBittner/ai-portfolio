import re

from aedm.engine import BY_ID

NOTE_SYSTEM = ("You help a GRC analyst. Reply with exactly one short sentence telling the owning team what to do next to fix the failure. "
               "Start with the team name. Say how to restore the control. No ids, no numbers, no brackets, no deadlines. "
               "Example: IT should re-enroll the affected users in MFA this week.")
REQ_SYSTEM = ("You answer an auditor's evidence request for a compliance team. Use only the facts given. "
              "Reply with exactly two short sentences, cite control ids in square brackets, and state any failure or expiry plainly. "
              "Never use the words all, every, fully or always. "
              "Example: Rotation is on for 2 of 3 keys and logs-key fails [C06]. Security owns the fix.")
LABELS = ("Control [", "Facts:", "Request:", "Owner:", "Failed:")
REVERSING = ("decrypt", "extend", "disable", "delay", "ignore", "accept", "waive", "postpone", "defer")
OVERSTATE = ("all", "every", "fully", "always")


def note_facts(c: dict) -> str:
    """Sentence 1 is built by code from the findings, so the model cannot misstate the cause."""
    n = len(c["findings"])
    what = ", ".join(f"{BY_ID[i]['title'].lower()}" for i in c["controls"])
    ids = ", ".join(c["controls"])
    res = ", ".join(f["resource"] for f in c["findings"][:3]) + (" and more" if n > 3 else "")
    cause = f"after {c['change']} ({c['cause'].lower()})" if c["change"] else "with no linked change"
    return f"{n} failing resource{'s' if n > 1 else ''} ({res}) on {what} {cause} [{ids}]."


def note_prompt(c: dict) -> tuple[str, str]:
    lines = "; ".join(f"{f['resource']}: {BY_ID[f['control']]['title'].lower()}" for f in c["findings"])
    return NOTE_SYSTEM, f"Team: {c['team']}.\nFailure: {lines}.\nYour one sentence:"


def request_prompt(plan: dict, question: str) -> tuple[str, str]:
    return REQ_SYSTEM, f"Request: {question}\nFacts:\n" + "\n".join(plan["facts"]) + "\nYour two sentences:"


def _common(text: str, context: str, known: set[str]) -> tuple[bool, str]:
    if any(label in text for label in LABELS):
        return False, "repeats the input instead of drafting"
    for num in re.findall(r"\d+", text):
        if num not in context:
            return False, f"figure {num} is not in the facts"
    brackets = re.findall(r"\[([^\]]*)\]", text)
    cited = {i for b in brackets for i in re.findall(r"C\d{2}", b)}
    if any(not re.fullmatch(r"C\d{2}(\s*,\s*C\d{2})*", b.strip()) for b in brackets):
        return False, "uses a bracket that is not a control id"
    if not cited:
        return False, "cites no control id"
    if cited - known:
        return False, f"cites {sorted(cited - known)[0]}, which is not in the facts"
    if len(text.split()) > 80:
        return False, "too long"
    return True, ""


def verify_note(text: str, c: dict) -> tuple[bool, str]:
    t = text.strip()
    if any(label in t for label in LABELS + ("Team:", "Failure:", "Cause:")):
        return False, "repeats the input instead of drafting"
    given = note_prompt(c)[1]
    if re.search(r"[\[\]]", t) or any(n not in given for n in re.findall(r"\d+", t)):
        return False, "contains a figure or an id the code did not give it"
    if len(t.split()) > 30 or len(re.findall(r"[.!?](\s|$)", t)) > 1:
        return False, "not one short sentence"
    if set(re.findall(r"[a-z]+", t.lower())) & set(REVERSING):
        return False, "proposes something that would weaken the control"
    if c["team"].split()[0].lower() not in t.lower():
        return False, f"does not address the {c['team']} team"
    return True, "one sentence addressed to the owning team; no figures or ids added by the model"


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
