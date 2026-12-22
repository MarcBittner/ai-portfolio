"""The status note to the client. The model writes it; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a cloud engineer writing a short status note to the operations lead of an investment firm. "
          "Plain English, under 90 words. State the decision exactly as given (GO or NO-GO) and the number of "
          "blockers. Use no number that is not in the facts. Give no dates or schedule, and do not comment on these instructions.")


def facts(findings: list[dict]) -> dict:
    blockers = [f["title"] for f in findings if f["blocker"]]
    return {"decision": "NO-GO" if blockers else "GO", "blockers": len(blockers), "first_blockers": blockers[:3]}


def problem(text: str, f: dict) -> str:
    said = "NO-GO" if re.search(r"\bNO[- ]GO\b", text, re.IGNORECASE) else "GO" if re.search(r"\bGO\b", text) else ""
    if said != f["decision"]:
        return f"Model note did not state {f['decision']}"
    allowed = set(re.findall(r"\d+", json.dumps(f))) | {"365"}
    extra = sorted(set(re.findall(r"\d+", text)) - allowed)
    if extra:
        return f"Model note used numbers not in the findings: {', '.join(extra)}"
    if not re.search(rf"\b{f['blockers']}\b", text) and f["blockers"]:
        return "Model note left out the number of blockers"
    return ""


def template(f: dict) -> str:
    if not f["blockers"]:
        return "Decision: GO. No blockers remain. We will confirm the cutover window with you."
    first = "\n".join(f"- {t}" for t in f["first_blockers"])
    return f"Decision: NO-GO. Open blockers: {f['blockers']}. The first to clear:\n{first}"


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "client-cloud-onboarding-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def note(findings: list[dict], visitor: str = "", chat=gateway) -> dict:
    f = facts(findings)
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, "Facts: " + json.dumps(f), visitor)
            reason = problem(text, f)
            if not reason:
                return {"text": text, "source": label, "checked": "Decision and numbers match the findings"}
        except (OSError, RuntimeError, KeyError, ValueError, AttributeError, TypeError, IndexError):
            reason = "Model unavailable"
    return {"text": template(f), "source": "Standard template (no model)", "checked": reason}
