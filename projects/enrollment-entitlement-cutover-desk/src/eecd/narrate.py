"""Leadership status note: code supplies the facts, the model phrases, code checks every number and name."""
import re

SYSTEM = ("You write a three-sentence status note for engineering leadership about a system modernization. "
          "Use only the facts given. Do not invent numbers, names or dates. Say what is blocked, why, and when the work could finish.")


def facts_for(report: dict, plan: dict) -> dict:
    parts = [f"{report['total']} entitlement records compared; parity between the legacy system and the new service is {report['parity'] * 100:.1f} percent.",
             f"Migration defects: {report['counts']['migration']}. Legacy over-grants awaiting sign-off: {report['counts']['legacy']}."]
    for k, v in sorted(report["open_causes"].items()):
        parts.append(f"{k}: {report['causes'][k]} ({v}).")
    blocked = next((w for w in plan["waves"] if w["id"] == plan["first_blocked"]), None)
    if blocked:
        parts.append(f"Wave {blocked['wave']} ({blocked['id']}) is blocked: {blocked['why']}.")
    parts.append(f"With {plan['engineers']} engineers and a freeze in weeks {plan['freeze'][0]} to {plan['freeze'][1]}, the last wave cuts over in week {plan['finish_week']}.")
    return {"text": " ".join(parts), "must_any": ["blocked", "block"] if blocked else ["ready", "parity"]}


def build_prompt(facts: dict) -> tuple[str, str]:
    return SYSTEM, f"Facts:\n{facts['text']}\n\nWrite the status note."


def verify(text: str, facts: dict) -> tuple[bool, str]:
    low = text.lower()
    allowed = set(re.findall(r"\d+(?:\.\d+)?", facts["text"]))
    extra = [n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in allowed]
    if extra:
        return False, f"states number(s) {extra} that are not in the facts"
    ids = set(re.findall(r"\b(?:c\d|s\d\d|o\d+)\b", low))
    stray = sorted(i for i in ids if i not in facts["text"].lower())
    if stray:
        return False, f"names {stray} that are not in the facts"
    if not any(m in low for m in facts["must_any"]):
        return False, "does not say what is blocked or ready"
    return True, "numbers and names match the facts"
