import re

from eoh.engine import CODES
from eoh.library import DECISIONS

OVERSTATE = ("all", "every", "fully", "always", "safe", "compliant", "guarantee", "guaranteed", "never", "unanimous", "unanimously")
WEAKEN = ("waive", "ignore", "defer", "postpone", "disable", "skip", "accept the risk", "delay")
LABELS = ("Facts:", "System:", "Findings:", "Candidate:", "Decision:", "Your ")

STEP_SYSTEM = ("You help an engineering leader. Reply with exactly one short sentence saying what the owning team does next to close the "
               "findings on this system. Start with the team name. No ids, no numbers, no brackets. "
               "Example: Data should move the warehouse credentials into the org vault this week.")
ADR_SYSTEM = ("You help a Head of Product write the limitations section of a decision record in plain language. Use only the facts given. "
              "Reply with exactly two short sentences. Cite fact ids in square brackets after each claim. State any missing agreement "
              "and any measured failure plainly. Example: Vendor terms are unsigned [D1a] and a leak was measured [D1c].")
DEBRIEF_SYSTEM = ("You write a two-sentence interview debrief for a hiring panel. Use only the facts given. First sentence: the decision "
                  "in the facts, with the vote counts. Second sentence: name the weakest dimension and what to probe next.")


def step_facts(system: dict, found: list[dict]) -> str:
    titles = "; ".join(CODES[f["code"]].lower() for f in found)
    return f"{system['name']} has {len(found)} finding{'s' if len(found) != 1 else ''}: {titles}."


def step_prompt(system: dict, found: list[dict]) -> tuple[str, str]:
    team = system["owner"] or "Platform"
    return STEP_SYSTEM, f"Team: {team}. System: {system['name']}. Findings: " + "; ".join(CODES[f["code"]].lower() for f in found) + ".\nYour one sentence:"


def adr_prompt(decision: dict) -> tuple[str, str]:
    lines = "\n".join(f"[{k}] {v}" for k, v in decision["facts"].items())
    return ADR_SYSTEM, f"Decision: {decision['title']}\nFacts:\n{lines}\nYour two sentences:"


def debrief_facts(c: dict, need: int, bar: float) -> str:
    verdict = "hire" if c["hire"] else "no hire"
    return (f"{c['name']}: {c['raw_votes']} of 3 interviewers at or above {bar} before calibration, {c['adj_votes']} of 3 after; "
            f"calibrated verdict {verdict}; weakest dimension {c['weakest']}.")


def debrief_prompt(c: dict, need: int, bar: float) -> tuple[str, str]:
    return DEBRIEF_SYSTEM, f"Facts: {debrief_facts(c, need, bar)}\nYour two sentences:"


def _numbers_ok(text: str, context: str) -> tuple[bool, str]:
    for num in re.findall(r"\d+(?:\.\d+)?", text):
        if num not in context:
            return False, f"figure {num} is not in the facts"
    return True, ""


def _words(text: str, banned: tuple[str, ...]) -> tuple[bool, str]:
    low = text.lower()
    for w in banned:
        if re.search(rf"\b{re.escape(w)}\b", low):
            return False, f"uses '{w}'"
    return True, ""


def _plain(text: str) -> tuple[bool, str]:
    if any(label in text for label in LABELS):
        return False, "repeats the input instead of drafting"
    if len(text.split()) > 70 or not text.strip():
        return False, "too long or empty"
    return True, ""


def verify_step(text: str, system: dict, found: list[dict]) -> tuple[bool, str]:
    t = text.strip()
    ok, why = _plain(t)
    if not ok:
        return ok, why
    if re.search(r"[\[\]]", t):
        return False, "uses a bracket"
    ok, why = _numbers_ok(t, step_prompt(system, found)[1])
    if not ok:
        return ok, why
    for check in (_words(t, WEAKEN), _words(t, OVERSTATE)):
        if not check[0]:
            return check
    team = system["owner"] or "Platform"
    if not t.lower().startswith(team.lower()):
        return False, f"does not start with the owning team ({team})"
    return True, ""


def verify_adr(text: str, decision_id: str = "D1", required: tuple[str, ...] = ("D1a", "D1c")) -> tuple[bool, str]:
    t = text.strip()
    ok, why = _plain(t)
    if not ok:
        return ok, why
    facts = DECISIONS[decision_id]["facts"]
    cited = {i for b in re.findall(r"\[([^\]]*)\]", t) for i in re.findall(r"D\d[a-z]", b)}
    brackets = re.findall(r"\[([^\]]*)\]", t)
    if any(not re.fullmatch(r"D\d[a-z](\s*,\s*D\d[a-z])*", b.strip()) for b in brackets):
        return False, "uses a bracket that is not a fact id"
    if cited - set(facts):
        return False, f"cites {sorted(cited - set(facts))[0]}, which is not in the facts"
    for r in required:
        if r not in cited:
            return False, f"leaves out {r}, a blocking fact"
    ok, why = _numbers_ok(re.sub(r"\[[^\]]*\]", "", t), " ".join(facts.values()))
    if not ok:
        return ok, why
    for check in (_words(t, WEAKEN), _words(t, OVERSTATE)):
        if not check[0]:
            return check
    return True, ""


def verify_debrief(text: str, c: dict, need: int, bar: float) -> tuple[bool, str]:
    t = text.strip()
    ok, why = _plain(t)
    if not ok:
        return ok, why
    ok, why = _numbers_ok(t, debrief_facts(c, need, bar))
    if not ok:
        return ok, why
    if c["weakest"].split()[0].lower() not in t.lower():
        return False, f"does not name the weakest dimension ({c['weakest']})"
    low = t.lower()
    says_no = "no hire" in low or "not hire" in low or "do not" in low or "don't" in low
    says_yes = re.search(r"\bhire\b", low) is not None and not says_no
    if c["hire"] and says_no or (not c["hire"] and says_yes):
        return False, "contradicts the calibrated verdict"
    return _words(t, OVERSTATE)
