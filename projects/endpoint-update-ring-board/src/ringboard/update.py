"""Leadership update: facts come from the fleet; a model may reword them, and code checks the result."""
import re

from . import gateway
from .fleet import Fleet

SYSTEM = ("Rewrite these endpoint rollout facts as a short update for non-technical leadership. "
          "Plain English, at most 120 words. Keep every number and product name exactly as given. "
          "Add no numbers, causes, dates or promises that are not in the facts.")


def facts(fleet: Fleet) -> list[str]:
    lines = []
    for r in fleet.board()["releases"]:
        line = (f"{r['name']}: {r['now']['pct']}% installed today, {r['forecast']}% forecast by day {r['deadline_day']}, "
                f"target {r['target']}%. {r['status']}.")
        if r["blocker"]:
            line += f" Blocker: {r['blocker']['title']}."
        if r["exception"]:
            line += f" {r['exception']['devices']} devices under an exception owned by {r['exception']['owner']}."
        lines.append(line)
    return lines


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").removesuffix(".0") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def problems(text: str, source: list[str]) -> list[str]:
    joined = "\n".join(source)
    found = []
    invented = _numbers(text) - _numbers(joined)
    if invented:
        found.append("numbers not in the facts: " + ", ".join(sorted(invented)))
    for name in ("macOS", "Windows", "Ubuntu", "iOS"):
        if name in joined and name not in text:
            found.append(f"{name} is missing")
    for line in source:
        if not _numbers(line.split("forecast")[0]) <= _numbers(text):
            found.append("a release lost its current figure")
            break
    low, facts_low = text.lower(), joined.lower()
    if any(w in low and w not in facts_low for w in ("due to", "because", "caused by")):
        found.append("it gives a cause the facts do not")
    if "exception" in facts_low and "exception" not in low:
        found.append("the exception is not called an exception")
    if any("On track." not in line for line in source) and re.search(r"\b(all|every)\b[^.]*on track|going well", low):
        found.append("it says more is on track than is")
    return found


def draft(fleet: Fleet, visitor: str = "") -> dict:
    source = facts(fleet)
    plain = f"Endpoint update status, day {fleet.day}.\n" + "\n".join(source)
    if not gateway.configured():
        return {"text": plain, "written_by": "built-in template", "note": ""}
    try:
        text, _, label = gateway.chat(SYSTEM, "\n".join(source), visitor)
    except gateway.GatewayError as e:
        return {"text": plain, "written_by": "built-in template", "note": f"The model did not answer ({e})."}
    bad = problems(text, source)
    if bad:
        return {"text": plain, "written_by": "built-in template", "note": "Model draft rejected: " + "; ".join(bad) + "."}
    return {"text": text.strip(), "written_by": label or "model", "note": "Checked against the figures."}
