"""Leadership readout. A language model may write it; code checks it, and a template stands in if it fails."""
import json
import os
import re
import urllib.request

from .db import CANDIDATE

SYSTEM = ("You write a release readiness note for leadership at an autonomous vehicle team. Use only the facts given. "
          "Mention every P1 scenario ID exactly. Do not say the build is safe, ready or approved. Invent no numbers. "
          "Under 110 words, plain sentences.")


def facts(risks: list[dict], odd: list[dict]) -> str:
    counts = {k: sum(1 for c in odd if c["status"] == k) for k in ("Keep in domain", "Restrict", "Hold",
                                                                    "Not reviewed")}
    lines = [f"Build: {CANDIDATE}", "Conditions: " + ", ".join(f"{v} {k.lower()}" for k, v in counts.items())]
    for r in risks:
        action = r["mitigation"]["action"].replace("_", " ") if r["mitigation"] else "no mitigation yet"
        lines.append(f"{r['priority']} {r['id']} {r['name']}: reported {r['outcome']}; {action}")
    return "\n".join(lines)


def problem(text: str, source: str, risks: list[dict]) -> str:
    missing = [r["id"] for r in risks if r["priority"] == "P1" and r["id"] not in text]
    if missing:
        return f"Model draft left out {', '.join(missing)}"
    if re.search(r"\b(is|are) (now )?(safe|ready|approved|cleared)\b", text, re.IGNORECASE):
        return "Model draft declared the build safe or ready"
    known = set(re.findall(r"\d+", source))
    invented = [n for n in re.findall(r"\d+", text) if n not in known]
    if invented:
        return f"Model draft used a number that is not in the data ({invented[0]})"
    return ""


def template(risks: list[dict], source: str) -> str:
    head = source.split("\n")[:2]
    body = [f"- {line}" for line in source.split("\n")[2:]] or ["- No open risks."]
    urgent = sum(1 for r in risks if r["priority"] == "P1")
    return "\n".join([f"Readiness readout for {CANDIDATE}.", head[1] + ".",
                      f"Open risks: {len(risks)}, of which {urgent} are P1.", *body])


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "driverless-readiness-review"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def write(risks: list[dict], odd: list[dict], visitor: str = "", chat=gateway) -> dict:
    source = facts(risks, odd)
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, source, visitor)
            reason = problem(text, source, risks)
            if not reason:
                return {"text": text, "source": label, "checked": "Names every P1 risk and adds no numbers"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(risks, source), "source": "Fixed template (no model)", "checked": reason}
