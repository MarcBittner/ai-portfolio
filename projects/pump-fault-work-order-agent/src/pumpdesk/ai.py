"""The model writes the handover note; code checks it against the readings before it is shown."""
import json
import os
import re
import urllib.request

SYSTEM = ("You write a shift handover note for a plant operator from the facts given. Three short sentences: "
          "what is wrong, the likely cause, what to do first. Plain sentences, no list numbers. Start with the pump tag. "
          "Use only tags and numbers that appear in the facts. "
          "If the facts say the cause is unclear, say so and do not guess.")
TAG = re.compile(r"\b[A-Z]{1,4}-\d{2,4}[A-Z]?\b")
NUMBER = re.compile(r"(?<![\w.-])\d+(?:\.\d+)?")


def facts(case: dict) -> str:
    cause = next((c["name"] for c in case["causes"] if c["key"] == case["cause"]), "unclear, needs inspection")
    changed = [f"{t['tag']} {t['name']} went from {t['before']} to {t['now']} {t['unit']}"
               for t in case["trends"] if t["direction"] != "steady"]
    return "\n".join([f"Pump: {case['asset']} {case['name']}", f"Likely cause: {cause}", *changed,
                      f"First step: {case['work_order']['steps'][0]}"])


def problem(text: str, case: dict, source: str) -> str:
    invented = set(TAG.findall(text)) - set(TAG.findall(source))
    if invented:
        return f"Model note named equipment that is not in this case: {', '.join(sorted(invented))}"
    numbers = {float(n) for n in NUMBER.findall(TAG.sub("", text))}
    extra = numbers - {float(n) for n in NUMBER.findall(TAG.sub("", source))}
    if extra:
        return f"Model note used numbers that are not in the readings: {', '.join(str(n) for n in sorted(extra))}"
    if not text.rstrip().endswith(".") or len(re.findall(r"\.(?:\s|$)", text)) < 2:
        return "Model note was not written in full sentences"
    if case["asset"] not in text:
        return "Model note did not name the pump"
    return ""


def template(case: dict) -> str:
    top = case["causes"][0]
    if case["cause"]:
        why = f"Likely cause: {top['name'].lower()}. Evidence: {top['fits'][0]}."
    else:
        why = "The cause is not clear from the readings, so inspect before ordering parts."
    return f"{case['asset']} {case['name']} needs attention. {why} First step: {case['work_order']['steps'][0]}."


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "pump-fault-work-order"})
    with urllib.request.urlopen(req, timeout=8) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def handover(case: dict, visitor: str = "", chat=gateway) -> dict:
    source = facts(case)
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, source, visitor)
            reason = problem(text, case, source)
            if not reason:
                return {"text": text, "source": label, "checked": "Every tag and number matches the readings"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(case), "source": "Fixed template (no model)", "checked": reason}
