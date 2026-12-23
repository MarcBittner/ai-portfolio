"""Status note to the client. Code states the facts; a model may reword them and code checks the result."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a data consultant writing a short weekly status note to the client's finance lead about "
          "moving their reports to a new warehouse. Use only the facts given. Keep every report name and "
          "every number exactly. Add no numbers, dates or promises. Under 90 words.")


def template(state: dict) -> str:
    lines = [f"{state['matching']} of {state['total']} figures now match the old reports."]
    for r in state["reports"]:
        if r["status"] == "Signed off":
            lines.append(f"{r['name']}: matches the old report and is signed off.")
        elif r["differ"]:
            lines.append(f"{r['name']}: {r['differ']} figures still differ. Keep using the old report.")
        else:
            lines.append(f"{r['name']}: matches the old report. Ready for your review.")
    return "\n".join(lines)


def problem(text: str, facts: str, names: list[str]) -> str:
    left_out = [n for n in names if n.lower() not in text.lower()]
    if left_out:
        return f"Model draft left out {', '.join(left_out)}"
    extra = set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", facts))
    if extra:
        return "Model draft added a number that is not in the facts"
    if "keep using the old report" in facts.lower() and "old report" not in text.lower():
        return "Model draft did not say to keep using the old report"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "user-agent": "plant-report-migration-signoff"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def draft(state: dict, chat=gateway) -> dict:
    facts = template(state)
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, facts)
            reason = problem(text, facts, [r["name"] for r in state["reports"]])
            if not reason:
                return {"text": text, "source": label, "checked": "Names each report and adds no numbers"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": facts, "source": "Fixed template (no model)", "checked": reason}
