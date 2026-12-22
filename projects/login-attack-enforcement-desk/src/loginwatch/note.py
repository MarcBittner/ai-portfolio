"""Plain-language incident note. A model may word it; code checks its numbers."""
import json
import os
import re
import urllib.request

SYSTEM = ("Write an incident update for Legal and Finance leaders in plain business words, under 90 words. "
          "Use only the facts given. Copy every number exactly and add no other numbers, dates or claims.")


def facts(totals: dict) -> dict[str, int]:
    return {"attack sign-in attempts": totals["attacks"], "attempts stopped": totals["attacks_stopped"],
            "accounts taken over": totals["taken_over"], "real players asked for an extra step":
            totals["players_challenged"], "real players blocked": totals["players_blocked"]}


def template(f: dict[str, int]) -> str:
    a, s, t, c, b = f.values()
    return (f"A password-reuse attack made {a} sign-in attempts in the last hour. Our rules stopped {s} of them. "
            f"{t} player accounts were taken over. {c} real players were asked for an extra step and {b} were blocked.")


def problem(text: str, f: dict[str, int]) -> str:
    found = {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*\d|\d", text)}
    missing = set(f.values()) - found - {0}
    invented = found - set(f.values())
    if invented:
        return f"Model draft added a number that is not in the data: {min(invented)}"
    if missing:
        return f"Model draft left out the figure {min(missing)}"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "login-attack-enforcement-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or "language model"


def write(totals: dict, visitor: str = "", chat=gateway) -> dict:
    f = facts(totals)
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, "\n".join(f"{k}: {v}" for k, v in f.items()), visitor)
            reason = problem(text, f)
            if not reason:
                return {"text": text, "source": label, "checked": "Every number matches the replay"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(f), "source": "Fixed template (no model)", "checked": reason}
