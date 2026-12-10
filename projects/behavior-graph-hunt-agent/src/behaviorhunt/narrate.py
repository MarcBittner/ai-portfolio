"""The model words the finding. Code keeps it only if every event it cites is real evidence."""

import re

from . import gateway
from .world import BY_ID

SYSTEM = ("You are a threat hunter. In at most three short sentences say why this behavior is abnormal for this person at this company. "
          "Cite event ids exactly as given, in square brackets. Use only the facts given. No preamble.")


def facts(finding: dict) -> str:
    lines = [f"Person: {finding['user']} ({finding['team']} team). Verdict from code: {finding['verdict']}."]
    for s in finding["signals"]:
        lines.append(f"- {s['text']} [{', '.join(s['events'][:3])}]")
    for i in _evidence(finding)[:6]:
        e = BY_ID[i]
        lines.append(f"{e.id}: day {e.day} {e.hour:02d}:00 {e.action} {e.target} {e.mb} MB")
    return "\n".join(lines)


def _evidence(finding: dict) -> list[str]:
    return list(dict.fromkeys(i for s in finding["signals"] for i in s["events"]))


def template(finding: dict) -> str:
    return " ".join(f"{s['text']} [{', '.join(s['events'][:2])}]." for s in finding["signals"])


def check(text: str, finding: dict) -> str | None:
    cited = set(re.findall(r"E\d{4}", text))
    if not cited:
        return "it cited no event"
    unknown = sorted(cited - set(_evidence(finding)))
    if unknown:
        return f"it cited events that are not in the evidence: {', '.join(unknown)}"
    return None


def explain(finding: dict, visitor: str = "") -> dict:
    answer = gateway.chat(SYSTEM, facts(finding), 120, visitor)
    if answer is None or "error" in answer or answer["tier"] == "offline":
        why = ("no model is configured" if answer is None else
               f"the model did not answer ({answer['error']})" if "error" in answer else "no model is reachable right now")
        return {"text": template(finding), "source": "template", "note": f"Written by code because {why}."}
    problem = check(answer["text"], finding)
    if problem:
        return {"text": template(finding), "source": "template", "note": f"The model's answer was rejected: {problem}.",
                "rejected": answer["text"], "model": answer["model"], "tier": answer["tier"]}
    return {"text": answer["text"], "source": "model", "model": answer["model"], "tier": answer["tier"],
            "note": f"Written by {answer['model'] or 'the model'} ({answer['tier']} tier); every cited event checked."}
