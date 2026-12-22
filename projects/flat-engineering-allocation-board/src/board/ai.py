"""Board update drafting. Code writes the figures; the model adds one next step, and code checks it."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a VP of Engineering at an insurer. In one sentence under 30 words, starting with 'Next,', say what "
          "engineering should do about the problem given. No numbers or number words. Do not claim compliance.")


def facts(plan: dict, standards: dict) -> dict:
    late = [r["name"] for r in plan["initiatives"] if not r["on_track"]]
    return {"on_track": plan["on_track"], "total": plan["total"], "late": late, "idle_lanes": plan["idle_lanes"],
            "blocked": standards["blocked"], "changes": len(standards["changes"])}


def template(f: dict) -> str:
    late = f"Late: {', '.join(f['late'])}." if f["late"] else "Nothing is forecast late."
    return (f"{f['on_track']} of {f['total']} initiatives are forecast to meet their date. {late} "
            f"{f['idle_lanes']} agent lanes are waiting on engineer review. "
            f"{f['blocked']} of {f['changes']} changes in flight break a shared engineering standard.")


def ask(f: dict) -> str:
    if f["late"]:
        return (f"Late: {', '.join(f['late'])}. Agent work is waiting because too few engineers can review it. "
                f"Name {f['late'][0]} in your sentence.")
    return "Nothing is late, but some agent work is waiting because too few engineers can review it."


def problem(text: str, f: dict) -> str:
    low = text.lower()
    if not low.startswith("next") or len(text.split()) > 40:
        return "Model did not give one short next step"
    if re.search(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|half|double|percent)\b", low):
        return "Model added a figure of its own"
    if f["late"] and not any(n.lower() in low for n in f["late"]):
        return "Model named no late initiative"
    if re.search(r"\bcomplian(t|ce)\b|\bon track\b|\bon schedule\b", low):
        return "Model made a status or compliance claim"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "user-agent": "flat-engineering-allocation-board"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def board_note(f: dict, chat=gateway) -> dict:
    reason = "No model configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, ask(f))
            text = " ".join(text.split())
            reason = problem(text, f)
            if not reason:
                return {"text": f"{template(f)} {text}", "source": f"Figures by code, next step by {label}",
                        "checked": "Next step adds no figures or status claims"}
        except (OSError, RuntimeError, KeyError, ValueError, TypeError):
            reason = "Model unavailable"
    return {"text": template(f), "source": "Plain template (no model)", "checked": reason}
