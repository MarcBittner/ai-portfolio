"""Where the model is used, and the checks its output has to pass before anyone sees it as fact."""

import re

from ircmd import engine, gateway
from ircmd.data import SCENARIOS, TOOLS

PICK_SYSTEM = ("You are assisting a security incident investigation. Pick the single most useful log source to check next. "
               "Reply with the source name only.")
SUMMARY_SYSTEM = ("You write the executive summary of a security incident for leadership. Use only the facts given. "
                  "Exactly three short plain sentences: what happened, what was affected, what is done next. "
                  "End each of the first two sentences with the evidence id it rests on, copied from the facts, such as [E1]. "
                  "Never blame a person. Add nothing that is not in the facts.")
BOARD_SYSTEM = ("You write two short sentences for a board risk report. Use only the facts given, add no numbers, "
                "name the region and the cause that need action.")
BLAME = ("careless", "negligen", "fault of", "should have known", "failed to follow", "human error")
OVERCLAIM = ("no data was", "no customer data", "fully contained", "fully resolved", "no impact", "no further risk")


def label(r: dict) -> str:
    return f"{r['label'] or r['tier']} ({r['ms']} ms)"


def next_tool(case: dict, visitor: str, use_model: bool = True) -> dict:
    """The model proposes a collector; code accepts it only if it is a known read-only one not yet run."""
    left = engine.remaining(case)
    if not left:
        raise ValueError("every source has been checked")
    fallback = {"tool": left[0], "chosen_by": "playbook", "note": ""}
    if not use_model:
        return fallback
    found = "; ".join(e["signal"].replace("_", " ") for e in case["evidence"] if not e["injection"]) or "nothing yet"
    prompt = (f"Alert: {SCENARIOS[case['scenario']]['alert']}\nFound so far: {found}.\n"
              f"Unchecked sources: {', '.join(left)}.\nSource name:")
    try:
        r = gateway.chat(PICK_SYSTEM, prompt, visitor, max_tokens=12, timeout=20, attempts=1)
    except RuntimeError as e:
        return fallback | {"note": f"model unavailable ({e}); playbook order used"}
    named = [t for t in TOOLS if re.search(rf"\b{t}\b", r["text"].lower())]
    if r["tier"] != "offline" and len(named) == 1 and named[0] in left:
        return {"tool": named[0], "chosen_by": "agent", "note": f"picked by {label(r)}"}
    why = "no model answered" if r["tier"] == "offline" else f"its answer '{r['text'].strip()[:60]}' was not one unchecked source"
    return fallback | {"note": f"{why} ({r['tier']} tier); playbook order used"}


def facts(case: dict) -> str:
    a = engine.assess(case)
    lines = [f"{e['text'].rstrip('.')} [{e['id']}]." for e in case["evidence"] if not e["injection"]]
    done = [k.replace("_", " ") for k, v in case["actions"].items() if v.startswith("approved")]
    return (f"{SCENARIOS[case['scenario']]['title']}. Severity {a['severity']}: {a['severity_reason']}. "
            f"Likely cause ({a['confidence']} confidence): {a['root_cause_text']}.\n" + "\n".join(lines)
            + (f"\nContainment approved: {', '.join(done)}." if done else ""))


def template_summary(case: dict) -> str:
    a = engine.assess(case)
    refs = "".join(f"[{e['id']}]" for e in case["evidence"] if not e["injection"] and e["signal"] != "expected_activity")
    impact = {"SEV1": f"Customer data was read: {a['severity_reason'].split('(')[-1].rstrip(')')}.",
              "SEV2": "The evidence shows hostile access; it has not shown customer data being read.",
              "SEV4": "Nothing was exposed beyond what the approved change covers."}.get(a["severity"], "Impact is not yet established.")
    nxt = CORRECT_NEXT.get(a["root_cause"], "Responders keep collecting evidence.")
    return f"{a['root_cause_text']} {refs}. {impact} {nxt}"


CORRECT_NEXT = {k: f"Next: {v[0][0][0].lower()}{v[0][0][1:]}, owned by {v[0][1]}." for k, v in engine.CORRECTIVE.items()}


def check(text: str, case: dict) -> str:
    """Empty string when the draft may be shown as the summary, else the reason it is rejected."""
    low = text.lower()
    ids = {e["id"] for e in case["evidence"] if not e["injection"]}
    cited = re.findall(r"\bE\d+\b", text)
    if any(not re.fullmatch(r"E\d+(, ?E\d+)*", b) for b in re.findall(r"\[([^\]]*)\]", text)):
        return "has a bracketed reference that is not an evidence id"
    if not cited:
        return "cites no evidence"
    if stray := [c for c in cited if c not in ids]:
        return f"cites {stray[0]}, which is not usable evidence"
    source = facts(case).replace(",", "")
    for n in re.findall(r"\d+(?:\.\d+)?", re.sub(r"\bE\d+\b|SEV\d", "", text).replace(",", "")):
        if n not in source:
            return f"figure {n} is not in the facts"
    if w := next((w for w in BLAME if w in low), None):
        return f"blames a person ('{w}')"
    if w := next((w for w in OVERCLAIM if w in low), None):
        return f"claims more than the evidence shows ('{w}')"
    if re.search(r"\b(money|funds|stolen|exfiltrat)", low) and not re.search(r"money|funds|stolen|exfiltrat", source.lower()):
        return "claims a loss the evidence does not show"
    if "changed no" in source and re.search(r"(?<!nothing )(?<!was )\b(changed|modified|altered)\b(?! no)", low):
        return "says something was changed when the evidence says it was not"
    if engine.assess(case)["severity"] == "SEV4" and re.search(r"\b(contain|isolat|revok|disabl|block|stop)", low):
        return "asks for containment although this is an approved change"
    if engine.assess(case)["severity"] == "SEV1" and not re.search(r"data|customer|record|object", low):
        return "leaves out the data exposure"
    return ""


def summary(case: dict, visitor: str) -> dict:
    out = {"summary": template_summary(case), "source": "code template", "draft": None, "rejected": None, "tier": None}
    try:
        r = gateway.chat(SUMMARY_SYSTEM, facts(case) + "\nThree sentences with ids in square brackets:", visitor, max_tokens=140, timeout=75)
    except RuntimeError as e:
        return out | {"rejected": f"model unavailable ({e})"}
    out["tier"] = r["tier"]
    if r["tier"] == "offline":
        return out | {"rejected": "no model answered (offline tier)"}
    text = re.sub(r"(?m)^\s*\[?\d[\]).]\s*", "", r["text"]).strip()
    why = check(text, case)
    if why:
        return out | {"draft": r["text"], "rejected": why}
    return out | {"summary": text, "source": f"drafted by {label(r)}, passed the checks"}


def check_board(text: str, b: dict) -> str:
    low = text.lower()
    source = repr(b)
    for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")):
        if n not in source:
            return f"figure {n} is not in the report"
    if b["worst_region"].lower() not in re.findall(r"[a-z]+", low):
        return f"does not name the region that needs action ({b['worst_region']})"
    if b["top_cause"].split("_")[0] not in low:
        return "does not name the leading cause"
    return ""


def board_note(visitor: str) -> dict:
    b = engine.board()
    w = b["regions"][b["worst_region"]]
    cause = b["top_cause"].replace("_", " ")
    template = (f"{b['worst_region']} is the weakest region: containment takes a median {w['median_contain']:g} minutes. "
                f"The leading cause is {cause}.")
    out = {"note": template, "source": "code template", "draft": None, "rejected": None}
    prompt = (f"Weakest region: {b['worst_region']}, median {w['median_contain']:g} minutes to contain, {w['actions_closed_pct']} percent "
              f"of corrective actions closed. All regions median {b['all']['median_contain']:g} minutes. Leading cause: {cause}.")
    try:
        r = gateway.chat(BOARD_SYSTEM, prompt, visitor, max_tokens=90, timeout=75)
    except RuntimeError as e:
        return out | {"rejected": f"model unavailable ({e})"}
    if r["tier"] == "offline":
        return out | {"rejected": "no model answered (offline tier)"}
    why = check_board(r["text"], b)
    if why:
        return out | {"draft": r["text"], "rejected": why}
    return out | {"note": r["text"], "source": f"drafted by {label(r)}, passed the checks"}


def postmortem(case: dict, summary_text: str) -> str:
    a = engine.assess(case)
    sc = SCENARIOS[case["scenario"]]
    rows = "\n".join(f"| {r['time']} | {r['ref']} | {'(untrusted text, not acted on)' if r['kind'] == 'untrusted text' else r['text']} |"
                     for r in engine.timeline(case))
    acts = "\n".join(f"- {p['label']}: {p['state']}" for p in engine.proposals(case)) or "- none"
    fixes = "\n".join(f"- [ ] {t} (owner: {o}; done when a test proves it)" for t, o in engine.CORRECTIVE.get(a["root_cause"], []))
    clock = f"{a['clock']['what']}: {a['clock']['hours']} hours from {a['clock']['from']} UTC (legal decides)" if a["clock"] else "none started"
    return f"""# Postmortem: {sc['title']} ({a['region']})

Severity: {a['severity']}, {a['severity_reason']}
Detected: {sc['detected']} UTC
Notification clock: {clock}

## Summary
{summary_text}

## Timeline (UTC)
| Time | Evidence | What happened |
|---|---|---|
{rows}

## Root cause
{a['root_cause_text']} (confidence: {a['confidence']})

## Not checked
{', '.join(a['not_checked']) or 'every available source was checked'}

## Containment
{acts}

## Corrective actions
{fixes or '- none yet'}

## Evidence chain
{len(case['evidence'])} items, {'intact' if not a['chain_broken_at'] else 'BROKEN at ' + a['chain_broken_at']}; head hash {case['evidence'][-1]['hash'][:16] if case['evidence'] else '-'}
"""
