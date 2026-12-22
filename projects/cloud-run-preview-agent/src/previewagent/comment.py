"""The pull request comment. A model may write it; code checks it before it is shown."""
import json
import os
import urllib.request

SYSTEM = ("You write a short pull request comment for engineers about a preview environment. Use only the facts given. "
          "Copy every rule name and every failed check name exactly. A fixed problem is no longer true of the preview. "
          "Do not add opinions or next steps. Under 70 words.")
VERDICTS = {"ready": "ready for review", "checks_failed": "blocked by failed checks",
            "needs_person": "waiting for a person"}


def facts(result: dict) -> tuple[str, list[str]]:
    attempts = result["attempts"]
    still_open = sorted({f["rule"] for f in attempts[-1]["findings"]})
    fixed = sorted({f["rule"] for a in attempts for f in a["findings"]} - set(still_open))
    failed = [c["name"] for c in result["checks"] if not c["passed"]]
    lines = [f"Preview pr-{result['number']} is {VERDICTS[result['verdict']]}.",
             f"Policy problems the agent fixed before deploying: {', '.join(fixed) or 'none'}.",
             f"Policy problems still open: {', '.join(still_open) or 'none'}.",
             f"Failed checks: {'; '.join(failed) or 'none'}."]
    return "\n".join(lines), fixed + still_open + failed


def problem(text: str, required: list[str], fixed: bool) -> str:
    low = text.lower()
    missing = [item for item in required if item.lower() not in low]
    if missing:
        return "Model draft left out " + ", ".join(missing)
    if fixed and "fixed" not in low:
        return "Model draft did not say what was fixed"
    if "deployed to production" in low or "accessible" in low:
        return "Model draft claimed something the facts do not say"
    return ""


def gateway(prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "cloud-run-preview-agent"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return data["choices"][0]["message"]["content"].strip(), data.get("x_label") or "language model"


def write(result: dict, visitor: str = "", chat=gateway) -> dict:
    text, required = facts(result)
    reason = "No model is configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            draft, label = chat(text, visitor)
            reason = problem(draft, required, any(len(a["findings"]) for a in result["attempts"][:-1]))
            if not reason:
                return {"text": draft, "source": label, "note": "Checked: names every finding and failed check"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": text, "source": "Fixed template", "note": reason}
