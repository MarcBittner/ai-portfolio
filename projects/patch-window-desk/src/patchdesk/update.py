"""Weekly client update. A model may word it; code checks every number before it is shown."""
import json
import os
import re
import urllib.request

SYSTEM = ("Write a short weekly status note to a non-technical government client from the facts given. "
          "Plain English, under 110 words, no jargon. Use only the numbers given and write them as digits. "
          "Say clearly if anything is overdue or over budget.")


def template(f: dict) -> str:
    over = f["ai_spend"] - f["ai_budget"]
    ai = (f"AI service spend is ${f['ai_spend']:,} against a ${f['ai_budget']:,} budget"
          + (f", ${over:,} over." if over > 0 else ", within budget."))
    return (f"This week. Servers fully patched: {f['patched']} of {f['servers']}, with {f['scheduled']} more scheduled. "
            f"Security findings closed with scan evidence: {f['closed']}. Still open: {f['open']}, of which "
            f"{f['overdue']} are past their due date. Analyst desktops on the new image: {f['desktops']} of "
            f"{f['analysts']}. Cloud spend this month is ${f['spend']:,} against a ${f['budget']:,} budget. {ai}")


def problem(text: str, f: dict) -> str:
    allowed = {str(v) for v in f.values()} | {str(abs(f["ai_spend"] - f["ai_budget"]))}
    used = {n.replace(",", "") for n in re.findall(r"\d[\d,]*\d|\d", text)}
    if used - allowed:
        return f"Model draft used a number that is not in the data: {min(used - allowed)}"
    if f["overdue"] and ("overdue" not in text.lower() and "past" not in text.lower()):
        return "Model draft left out the overdue findings"
    if f["ai_spend"] > f["ai_budget"] and "over" not in re.sub(r"overdue", "", text.lower()):
        return "Model draft did not say AI spend is over budget"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "user-agent": "patch-window-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or "language model"


def weekly(f: dict, chat=gateway) -> dict:
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, json.dumps(f))
            reason = problem(text, f)
            if not reason:
                return {"text": text, "source": label, "checked": "Every number matches the data on screen"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(f), "source": "Fixed template (no model)", "checked": reason}
