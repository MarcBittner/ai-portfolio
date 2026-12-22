"""The executive delivery review. A model may word it; code checks it against the plan."""
import json
import os
import re
import urllib.request

SYSTEM = ("You write a delivery review for a customer executive. Use only the facts given. Keep every number exactly "
          "as written and add no other numbers. Say the launch week. List each decision still needed. "
          "Write the launch week as 'week' followed by its number. Plain sentences, under 110 words.")


def facts(v: dict) -> list[str]:
    val = v["value"]
    last = val["pilot"][-1]
    out = [
        f"Forecast launch is week {v['launch_week']}; the committed launch is week {v['committed_week']}.",
        f"Launch confidence is {v['confidence']} out of 100.",
        (f"Pilot: {last['active']} of {last['users']} users active, {last['minutes']} minutes per claim against a "
         f"baseline of {val['baseline_minutes']:g} and a target of {val['target_minutes']:g}."),
        (f"First-year consumption forecast is ${val['first_year_spend']:,} against ${val['committed_spend']:,} "
         "at the committed date and full scope."),
    ]
    open_ = [b for b in v["blockers"] if not b["chosen"]]
    out += [f"Decision needed from the {b['decider']}: {b['title']}." for b in open_]
    if not open_:
        out.append("No decisions are waiting.")
    out.append("Recommendation: go." if v["go"] else "Recommendation: not ready to launch.")
    return out


def _numbers(text: str) -> set[str]:
    return {m.replace(",", "").removesuffix(".0") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def problem(text: str, v: dict) -> str:
    text = re.sub(r"(?m)^\s*\d+[.)]\s+", "", re.sub(r"(\d)\. (\d)", r"\1.\2", text))
    extra = _numbers(text) - _numbers(" ".join(facts(v)))
    if extra:
        return f"the model added numbers that are not in the plan ({', '.join(sorted(extra))})"
    if not re.search(rf"\bweek (?:is |of )?{v['launch_week']}\b", text.lower()):
        return f"the model left out the forecast launch week ({v['launch_week']})"
    for b in v["blockers"]:
        if not b["chosen"] and b["decider"].lower() not in text.lower():
            return f"the model left out the decision for the {b['decider']}"
    if not v["go"] and re.search(r"\bon track\b|(?<!not )\bready to launch\b", text.lower()):
        return "the model claimed the launch was on track"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "deployment-to-value-desk"})
    with urllib.request.urlopen(req, timeout=45) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return re.sub(r"(\d)\. (\d)", r"\1.\2", d["choices"][0]["message"]["content"].strip()), d.get("x_label") or d.get("x_tier") or "language model"


def draft(v: dict, visitor: str = "", chat=gateway) -> dict:
    lines = facts(v)
    reason = "No model is configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, "Facts:\n" + "\n".join(lines), visitor)
            found = problem(text, v)
            if not found:
                return {"text": text, "source": label,
                        "checked": "Every number matches the plan, the launch week and open decisions are all there"}
            reason = "Model draft rejected: " + found
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "The model did not answer"
    return {"text": "\n".join(lines), "source": "Plain summary written by code", "checked": reason}
