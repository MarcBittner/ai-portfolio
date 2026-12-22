"""Architecture review note. A model writes it; code checks the figures and the rollback."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a cloud engineer writing a short note for an architecture review. Use only the facts given. "
          "Quote both monthly figures exactly, name the region, and say how to roll back. Under 90 words. Plain text.")


def facts(plan: dict) -> str:
    return (f"Client: {plan['client']['name']}\nRegion: {plan['client']['region']}\n"
            f"Monthly today: ${plan['today_monthly']:,}\nMonthly after: ${plan['target_monthly']:,}\n"
            f"Peak call volume: {plan['volume']:g}x today\nWaves: {', '.join(w['name'] for w in plan['waves'])}\n"
            "Rollback: every wave has its own; the old database stays read-only for one week")


def problem(text: str, plan: dict) -> str:
    if re.search(r"(Client|Monthly today|Monthly after|Waves|Rollback):", text):
        return "Model draft repeated the fact list instead of writing a note"
    allowed = {f"{plan['today_monthly']:,}", f"{plan['target_monthly']:,}"}
    money = {m.rstrip(",") for m in re.findall(r"\$\s?([\d,]+)", text)}
    if money != allowed:
        return "Model draft did not quote exactly the two monthly figures"
    if plan["client"]["region"] not in text:
        return "Model draft did not name the region"
    if not re.search(r"\broll(s|ed|ing)?[ -]?back", text, re.IGNORECASE):
        return "Model draft did not say how to roll back"
    return ""


def template(plan: dict) -> str:
    return (f"{plan['client']['name']}: move the hand-built stack in {plan['client']['region']} to the shared "
            f"Terraform modules in {len(plan['waves'])} waves, sized for {plan['volume']:g}x peak calls. Estimated "
            f"monthly cost goes from ${plan['today_monthly']:,} to ${plan['target_monthly']:,}. Each wave has its "
            "own check and rollback, and the old database stays read-only for one week.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "contact-center-aws-modernization-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def review_note(plan: dict, visitor: str = "", chat=gateway) -> dict:
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, facts(plan), visitor)
            reason = problem(text, plan)
            if not reason:
                return {"text": text, "source": label, "checked": "Figures, region and rollback match the plan"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(plan), "source": "Standard template (no model)", "checked": reason}
