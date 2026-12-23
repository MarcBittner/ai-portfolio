"""The client briefing: a model may word it, code checks it against the published table."""
import json
import os
import re
import urllib.request

from .vocab import PHASES

SYSTEM = ("Write a briefing of at most 90 words for a pharma strategy team. Use only the rows given. "
          "Name the most advanced program and its company first. Name every program. Add no facts or numbers.")


def template(question: str, rows: list[dict]) -> str:
    if not rows:
        return "No published program matches this question yet."
    lead, rest = rows[0], rows[1:]
    lines = [f"{question} {lead['name']} from {lead['sponsor']} is furthest along ({PHASES[lead['phase']]}, "
             f"{lead['target']})."]
    lines += [f"{p['name']} ({p['sponsor']}): {PHASES[p['phase']]}, {p['target']}." for p in rest]
    return "\n".join(lines)


def problem(text: str, rows: list[dict], every: list[dict]) -> str:
    low = text.lower()
    left_out = [p["name"] for p in rows if p["name"].lower() not in low]
    if left_out:
        return f"Model draft left out {', '.join(left_out)}"
    here = {n.lower() for p in rows for n in [p["name"], *p["aliases"]]}
    stray = [p["name"] for p in every if p["name"].lower() not in here and p["name"].lower() in low]
    if stray:
        return f"Model draft brought in {', '.join(stray)}"
    stated = {int(m) for m in re.findall(r"\bphase\s*(\d)", low)}
    if stated - {p["phase"] for p in rows}:
        return "Model draft stated a phase no program here is in"
    return ""


def gateway(prompt: str) -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                         "max_tokens": 180}).encode(),
        headers={"content-type": "application/json", "user-agent": "drug-program-intel-pipeline"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip()


def briefing(question: str, rows: list[dict], every: list[dict], chat=None) -> dict:
    reason = "Model unavailable"
    if chat and rows:
        table = "\n".join(f"{p['name']} | {p['sponsor']} | {PHASES[p['phase']]} | {p['target']}" for p in rows)
        try:
            text = chat(f"Question: {question}\nprogram | company | phase | target\n{table}")
            reason = problem(text, rows, every)
            if not reason:
                return {"text": text, "source": "Language model",
                        "checked": "Names every program in the table and no other"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(question, rows), "source": "Built from the table (no model)", "checked": reason}
