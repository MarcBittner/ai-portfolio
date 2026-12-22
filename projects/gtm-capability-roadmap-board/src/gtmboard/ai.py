"""Drafts a user story with acceptance criteria. The model writes; code checks the shape."""
import json
import os
import urllib.request

SYSTEM = ("You write acceptance criteria for a business system change. Reply with exactly three lines and nothing else. "
          "Every line has the form: Given <situation>, when <action>, then <result>. "
          "Line 1 is the normal case, line 2 is a case the system must refuse, line 3 is the audit record. Example:\n"
          "Given an open case, when an agent closes it with a reason, then the case is closed.\n"
          "Given an open case, when an agent closes it without a reason, then the close is refused.\n"
          "Given a closed case, when an auditor opens its history, then who closed it and when are shown.")


def criteria_in(text: str) -> list[str]:
    lines = [ln.strip().lstrip("-*0123456789. ") for ln in text.splitlines()]
    return [ln for ln in lines
            if ln.lower().startswith("given") and " when " in ln.lower() and " then " in ln.lower()]


def story(r: dict) -> str:
    return f"As the {r['team']} team, we need to {r['need']}."


def template(r: dict) -> list[str]:
    s, stage = r["system"], r["stage"].lower()
    change = f"Given any change made by this feature, when an auditor opens the {s} history, "
    return [
        f"Given a valid record at the {stage} stage, when the user saves it in {s}, then they can {r['need']}.",
        f"Given a record missing required data, when the user submits it in {s}, then it is refused by name.",
        change + "then who, when, old value and new value are shown.",
    ]


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "user-agent": "gtm-capability-roadmap-board"})
    with urllib.request.urlopen(req, timeout=45) as res:
        d = json.load(res)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def draft(r: dict, chat=gateway) -> dict:
    prompt = f"System: {r['system']}\nStage: {r['stage']}\nRequest: {r['title']}\nNeed: {r['need']}"
    note = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt)
            found = criteria_in(text)
            if len(found) >= 3:
                return {"story": story(r), "criteria": found[:3], "source": label,
                        "note": "Checked: three Given/when/then criteria. Read them before approving."}
            note = "Model draft did not have three Given/when/then criteria"
        except (OSError, RuntimeError, KeyError, IndexError, ValueError):
            note = "Model unavailable"
    return {"story": story(r), "criteria": template(r), "source": "Standard template (no model)", "note": note}
