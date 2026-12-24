"""Model drafting for the decision memo and for new requirements, each checked by code."""

from __future__ import annotations

import json
import re

from signoff import llm

NUMBER = re.compile(r"(?<![A-Za-z\d.])\d+(?:\.\d+)?")
REF = re.compile(r"\b(?:[NRF]\d+|BAT|PCS|GEN|MGC|XFR|EMS)\b")
METHODS = ("test", "analysis", "simulation", "inspection")
UNITS = {"ms": "ms", "millisecond": "ms", "s": "s", "sec": "s", "second": "s", "min": "min", "minute": "min",
         "h": "h", "hour": "h", "hz": "Hz", "mw": "MW", "mwh": "MWh", "%": "%", "percent": "%"}
QUANTITY = re.compile(r"(\d+(?:\.\d+)?)\s*(milliseconds?|ms|seconds?|sec|s|minutes?|min|hours?|h|hz|mwh|mw|percent|%)(?![a-z])",
                      re.I)


class Rejected(Exception):
    pass


def template_memo(result: dict, release: str) -> str:
    v = result["releases"][release]
    head = f"{'YES' if v['yes'] else 'NO'}: release for {release}, {result['site']['title']}."
    if v["yes"]:
        m = result["model"]
        return (f"{head} Availability on held evidence is {m['backed_pct']}% against a {m['guarantee_pct']}% guarantee, "
                "and no check is open for this release.")
    return head + " " + " ".join(r["text"] for r in v["reasons"])


def check_memo(text: str, result: dict, release: str) -> str:
    v = result["releases"][release]
    want = "YES" if v["yes"] else "NO"
    text = " ".join(text.split())
    if not re.match(rf"{want}\b", text):
        raise Rejected(f"The memo must open with {want}, the computed verdict.")
    if len(text) > 900:
        raise Rejected("The memo is longer than 900 characters.")
    facts = template_memo(result, release) + " " + result["site"]["title"]
    stray = sorted(set(NUMBER.findall(text)) - set(NUMBER.findall(facts)))
    if stray:
        raise Rejected(f"Numbers that are not in the findings: {', '.join(stray)}.")
    stray = sorted(set(REF.findall(text)) - set(REF.findall(facts)))
    if stray:
        raise Rejected(f"References that are not in the findings: {', '.join(stray)}.")
    missed = sorted({r["ref"] for r in v["reasons"] if r["ref"] != "PKG"} - set(REF.findall(text)))
    if missed:
        raise Rejected(f"The memo leaves out open items: {', '.join(missed)}.")
    if v["yes"]:
        if f"{result['model']['backed_pct']}%" not in text or f"{result['model']['guarantee_pct']}%" not in text:
            raise Rejected("A YES memo must state the availability on held evidence and the guarantee.")
        if re.search(r"open items?(?! (is|are) open)", text, re.I) and not re.search(r"no (check|open item)", text, re.I):
            raise Rejected("A YES memo cannot report open items.")
    pending = {r["ref"] for r in v["reasons"] if "result yet" in r["text"]}
    for sentence in re.split(r"(?<=[.;])\s+", text):
        wrong = sorted(pending & set(REF.findall(sentence)))
        if wrong and re.search(r"fail|not meet|does not|do not", sentence, re.I):
            raise Rejected(f"{', '.join(wrong)} has not been run, so the memo cannot say it failed.")
    return text


def memo(result: dict, release: str, use_model: bool, visitor: str = "") -> dict:
    fallback = template_memo(result, release)
    out = {"text": fallback, "source": "rules", "note": ""}
    if not use_model:
        return out
    try:
        ans = llm.chat(
            "You write a release decision for an engineering office. Start with the word YES or NO exactly as given. "
            "Name each open item by its reference. Use no number or reference that is not in the findings. "
            "At most five short sentences.",
            f"Findings: {fallback}", visitor, max_tokens=220, timeout=40)
        out = {"text": check_memo(ans["text"], result, release), "source": "model", "note": ans["label"] or ans["model"]}
    except llm.GatewayUnavailable:
        out["note"] = "No model answered, so this memo was written by rules."
    except Rejected as exc:
        out["note"] = f"The model's memo was rejected. {exc} The rule-written memo is shown."
    return out


def quantity(need: str) -> tuple[str, str] | None:
    m = QUANTITY.search(need)
    if not m:
        return None
    unit = m.group(2).lower()
    return m.group(1), UNITS.get(unit) or UNITS[unit.rstrip("s")]


def check_requirement(draft: dict, need: str) -> dict:
    q = quantity(need)
    if not q:
        raise Rejected("The need states no measurable limit, so no requirement can be written. Ask the customer for one.")
    text = str(draft.get("text", "")).strip()
    if " shall " not in f" {text} ":
        raise Rejected("A requirement must say 'shall'.")
    if draft.get("method") not in METHODS:
        raise Rejected(f"The verification method must be one of: {', '.join(METHODS)}.")
    found = QUANTITY.findall(text)
    units = [(n, UNITS.get(u.lower()) or UNITS[u.lower().rstrip("s")]) for n, u in found]
    if units != [q]:
        raise Rejected(f"The requirement must carry the customer's limit, {q[0]} {q[1]}, and no other.")
    stray = sorted(set(NUMBER.findall(text)) - set(NUMBER.findall(need)))
    if stray:
        raise Rejected(f"Numbers the customer did not give: {', '.join(stray)}.")
    return {"text": text, "method": draft["method"]}


def rule_requirement(need: str) -> dict:
    body = need.strip().rstrip(".")
    body = re.sub(r"^(the )?(\w+) (must|should|will|needs to) ", r"the \2 shall ", body, flags=re.I)
    if " shall " not in f" {body} ":
        body = f"the system shall satisfy: {body}"
    return {"text": body[0].upper() + body[1:] + ".", "method": "test"}


def requirement(need: str, use_model: bool, visitor: str = "") -> dict:
    if not quantity(need):
        return {"accepted": False, "source": "rules",
                "note": "The need states no measurable limit, so no requirement can be written. Ask the customer for one."}
    note = ""
    if use_model:
        try:
            ans = llm.chat(
                "Turn a customer need into one testable engineering requirement. Reply with JSON only: "
                '{"text": "... shall ...", "method": "test|analysis|simulation|inspection"}. '
                "Keep the customer's number and unit. Add no other number.",
                need, visitor, max_tokens=120, timeout=40)
            found = re.search(r"\{.*\}", ans["text"], re.S)
            draft = check_requirement(json.loads(found.group(0)) if found else {}, need)
            return {"accepted": True, "source": "model", "note": ans["label"] or ans["model"], **draft}
        except llm.GatewayUnavailable:
            note = "No model answered, so this was written by rules."
        except (Rejected, ValueError, AttributeError) as exc:
            reason = str(exc) if isinstance(exc, Rejected) else "It was not readable JSON."
            note = f"The model's draft was rejected. {reason} The rule-written draft is shown."
    return {"accepted": True, "source": "rules", "note": note, **check_requirement(rule_requirement(need), need)}
