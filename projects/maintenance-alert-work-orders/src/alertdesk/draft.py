"""A work order draft with a fixed shape. The model may only word the summary, and code checks what it returns."""
import json
import os
import re
import urllib.request
from statistics import median

from pydantic import BaseModel, ValidationError

from . import data, models


class WorkOrder(BaseModel):
    title: str
    priority: str
    failure_mode: str
    confidence: float
    summary: str
    steps: list[str]
    parts: list[str]
    hours: float
    cites: list[str]
    written_by: str
    check: str


class Summary(BaseModel):
    summary: str
    cites: list[str]


def observed(machine: dict) -> str:
    dv, dt, dc = machine["change"]
    return (f"Vibration {machine['now'][0]:.1f} mm/s ({dv:+.0%}), temperature {machine['now'][1]:.0f} C "
            f"({dt:+.0f} C), current {machine['now'][2]:.1f} A ({dc:+.0%}) against this machine's first two weeks.")


def build(machine: dict, version: str, found: list[dict]) -> WorkOrder:
    mode, confidence = models.VERSIONS[version]["classify"](machine["change"], machine["now"])
    same = [o for o in found if o["mode"] == mode]
    dv, dt, _ = machine["change"]
    return WorkOrder(
        title=f"{machine['id']} {machine['name']}: check for {data.LABELS[mode].lower()}",
        priority="High" if dv > 0.5 or dt > 10 else "Medium",
        failure_mode=mode, confidence=round(confidence, 2), summary=observed(machine),
        steps=same[0]["steps"] if same else ["Lock out and tag out", "Inspect and record findings"],
        parts=same[0]["parts"] if same else [],
        hours=float(median(o["hours"] for o in same)) if same else 1.0,
        cites=[o["id"] for o in same], written_by="Template (no model)",
        check="Steps and parts copied from the cited work orders" if same
        else "No matching past work order, so no parts are proposed")


def problem(out: Summary, order: WorkOrder, facts: str) -> str:
    if not out.cites or set(out.cites) - set(order.cites):
        return "Model cited a work order it was not given"
    known = set(re.findall(r"\d+(?:\.\d+)?", facts))
    if set(re.findall(r"\d+(?:\.\d+)?", out.summary)) - known:
        return "Model stated a number that is not in the readings"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "maintenance-alerts"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


SYSTEM = ('You write one or two plain sentences telling a maintenance technician why a job was raised. Reply with JSON only: '
          '{"summary": "...", "cites": ["WO-..."]}. Use only the readings and work order ids given.')


def prompt_for(order: WorkOrder, found: list[dict]) -> str:
    past = "\n".join(f"{o['id']}: {o['title']}. {o['notes']}" for o in found if o["id"] in order.cites)
    return f"Job: {order.title}\nReadings: {order.summary}\nPast work orders:\n{past}"


def reword(order: WorkOrder, found: list[dict], visitor: str = "", chat=gateway) -> WorkOrder:
    reason = "Model unavailable"
    if order.cites and (chat is not gateway or os.environ.get("LLM_GATEWAY_URL")):
        facts = prompt_for(order, found)
        try:
            text, label = chat(SYSTEM, facts, visitor)
            out = Summary.model_validate_json(text[text.index("{"):text.rindex("}") + 1])
            reason = problem(out, order, facts)
            if not reason:
                return order.model_copy(update={"summary": out.summary, "written_by": label,
                                                "check": "Citations and every number match what the model was given"})
        except (ValidationError, ValueError):
            reason = "Model reply was not the required JSON"
        except (OSError, RuntimeError, KeyError):
            reason = "Model unavailable"
    return order.model_copy(update={"check": f"{reason}. Template summary kept"})
