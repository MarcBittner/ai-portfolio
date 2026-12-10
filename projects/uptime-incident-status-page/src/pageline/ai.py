"""The model drafts two texts in one call. Each is kept only if it passes its checks."""
import re

from pageline import gateway, guard
from pageline.engine import template_update
from pageline.scenarios import Scenario

SYSTEM = (
    "You are the on-call engineer writing two short notes about an outage. Answer in exactly this format and nothing else:\n"
    "SUMMARY: <one or two sentences for engineers saying what caused it, citing the notes like [E1]>\n"
    "PUBLIC: <one or two calm sentences telling customers that the feature is having problems and you are working on it>"
)


def split_reply(raw: str) -> tuple[str, str]:
    """The small fallback model sometimes labels both notes SUMMARY, so the second note is taken by position."""
    parts = [p.strip().strip("*").strip() for p in re.split(r"\**\b(?:SUMMARY|PUBLIC)\**:\**", raw)]
    notes = [p for p in parts[1:] if p]
    if parts[0] and len(notes) == 1:
        notes.insert(0, parts[0])
    notes += ["", ""]
    return notes[0], notes[1]


def code_summary(sc: Scenario, rc: dict) -> str:
    if rc["cause"] == "unknown":
        return "No cause reached the proof bar. " + " ".join(f"[{e.id}] {e.text}." for e in sc.evidence)
    by_id = {e.id: e for e in sc.evidence}
    return f"{rc['title']}. " + " ".join(f"[{i}] {by_id[i].text}." for i in rc["cites"])


def draft(sc: Scenario, inc: dict, rc: dict, visitor: str, use_model: bool) -> dict:
    summary = {"text": code_summary(sc, rc), "by": "code", "rejected": None}
    update = {"text": template_update(sc, inc), "by": "code", "rejected": None}
    model = {"used": False, "note": "Model off. Both texts come from code."}
    if use_model:
        why = "the cause is not yet known" if rc["cause"] == "unknown" else rc["title"].lower()
        prompt = (f"Broken feature: {sc.feature}. What we know: {why}.\n"
                  + "\n".join(f"[{e.id}] {e.text}" for e in sc.evidence) + "\n\nSUMMARY:")
        try:
            raw, tier, label = gateway.chat(SYSTEM, prompt, visitor, max_tokens=160)
        except gateway.GatewayError as e:
            model["note"] = f"No model answered ({e}). Both texts come from code."
        else:
            model = {"used": True, "note": f"Answered by the {tier} tier{f' ({label})' if label else ''}."}
            first, second = split_reply(raw)
            for target, text, check in (
                (summary, first, lambda t: guard.check_summary(sc, rc["cites"], t)),
                (update, second, lambda t: guard.check_update(sc, t, True)),
            ):
                problems = check(text) if text else ["The model did not follow the format."]
                if problems:
                    target["rejected"] = {"draft": text or raw[:400], "problems": problems}
                else:
                    target.update(text=text, by="model")
    return {"summary": summary, "update": update, "model": model}
