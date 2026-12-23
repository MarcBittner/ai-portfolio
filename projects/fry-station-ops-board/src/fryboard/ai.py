"""Shift report. The model writes the sentences; code checks every number against the database."""
import json
import os
import re
import urllib.request

SYSTEM = ("Write a shift report for a restaurant manager from the facts only. Three short sentences. "
          "Use only numbers that appear in the facts. Never guess a cause. If there are minutes with no signal, "
          "say that nothing is known about them. Never say anything was fixed. Plain sentences, no lists. Under 70 words.")
NUMBER = re.compile(r"\d+(?:[:.]\d+)?")
CLAIMS_REPAIR = re.compile(r"\b(fixed|resolved|repaired|solved)\b", re.IGNORECASE)


def facts(d: dict) -> str:
    s = d["store"]
    lines = [f"Store: {s['name']}", f"Uptime while reporting: {s['uptime']} percent",
             f"Baskets cooked: {s['baskets']} of {s['forecast']} forecast",
             f"Baskets lifted late: {s['late']}", f"Minutes stopped by faults: {s['fault_minutes']}",
             f"Minutes with no signal: {s['silent_minutes']}"]
    lines += [f"Fault {f['from']} to {f['to']}: {f['label']}, {f['minutes']} minutes. Action: {f['action']}"
              for f in d["faults"]]
    return "\n".join(lines)


def problem(text: str, source: str, silent: int) -> str:
    unknown = sorted(set(NUMBER.findall(text)) - set(NUMBER.findall(source)))
    if unknown:
        return f"Model draft used numbers that are not in the data: {', '.join(unknown)}"
    if CLAIMS_REPAIR.search(text):
        return "Model draft claimed a repair that the data does not record"
    if silent and "signal" not in text.lower():
        return "Model draft left out the minutes with no signal"
    return ""


def template(d: dict) -> str:
    s = d["store"]
    text = (f"{s['name']} cooked {s['baskets']} baskets against {s['forecast']} forecast, {s['late']} lifted late. "
            f"Uptime while reporting was {s['uptime']} percent, with {s['fault_minutes']} minutes stopped by faults.")
    if d["faults"]:
        worst = max(d["faults"], key=lambda f: f["minutes"])
        text += (f" Longest stop: {worst['label'].lower()} from {worst['from']}, {worst['minutes']} minutes. "
                 f"{worst['action']}")
    if s["silent_minutes"]:
        text += f" There was no signal for {s['silent_minutes']} minutes, so nothing is known about them."
    return text


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "fry-station-ops-board"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def report(d: dict, visitor: str = "", chat=gateway) -> dict:
    source, silent = facts(d), d["store"]["silent_minutes"]
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            prompt = f"Facts:\n{source}\n\nNow write the report as three full sentences of plain English."
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, source, silent)
            if not reason:
                return {"text": text, "source": label, "checked": "Every number is in the data and no repair is claimed"}
        except (OSError, RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            reason = "Model unavailable"
    return {"text": template(d), "source": "Standard report (no model)", "checked": reason}
