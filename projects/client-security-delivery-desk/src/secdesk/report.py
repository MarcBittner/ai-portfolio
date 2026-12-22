"""Client status report. The model may write the summary; code checks it against the record."""
import json
import os
import re
import urllib.request
from datetime import date

from .rules import RANK, overdue_days

SYSTEM = ("You explain the open security findings to a college's leadership. Use only the facts given. Name every "
          "finding id under 'Must name' and say what each problem is. The counts are already written above your text, "
          "so do not mention totals, lateness or what has been closed. Invent no numbers, dates or causes. "
          "Plain words, under 80 words.")
STATUS_CLAIM = r"\b(no|none|nothing|zero|all|closed|resolved|fixed|remediated|past due|overdue|late|on track)\b"


def facts(state: dict, institution: str, today: date) -> dict:
    inst = next(i for i in state["institutions"] if i["id"] == institution)
    mine = [f for f in state["findings"] if f["institution"] == institution]
    live = sorted((f for f in mine if f["status"] not in ("Closed", "Exception")), key=lambda f: RANK[f["severity"]])
    return {
        "name": inst["name"], "ciso": inst["ciso"],
        "open": len(live), "closed": sum(f["status"] == "Closed" for f in mine),
        "exceptions": sum(f["status"] == "Exception" for f in mine),
        "late": sum(1 for f in live if overdue_days(f, today)),
        "must": [f["id"] for f in live if f["severity"] in ("Critical", "High")],
        "lines": [f"{f['id']} {f['severity']}: {f['title']} ({f['status'].lower()}, "
                  f"owner {f['owner'] or 'not assigned'}, due {f['due']})" for f in live],
        "incidents": [f"{i['id']}: {i['title']}. {i['updates'][-1]}" for i in state["incidents"]
                      if i["institution"] == institution],
    }


def prompt(x: dict) -> str:
    return (f"Institution: {x['name']}\n"
            f"Must name: {', '.join(x['must']) or 'none'}\nFindings:\n" + "\n".join(x["lines"]) +
            "\nIncidents:\n" + ("\n".join(x["incidents"]) or "none"))


def problem(text: str, x: dict) -> str:
    missing = [m for m in x["must"] if m not in text]
    if missing:
        return f"Model draft left out {', '.join(missing)}"
    claim = re.search(STATUS_CLAIM, text, re.IGNORECASE)
    if claim:
        return f"Model draft made its own status claim ('{claim.group(0)}')"
    known = set(re.findall(r"\d+", prompt(x)))
    invented = [n for n in re.findall(r"\d+", text) if n not in known]
    if invented:
        return f"Model draft used a number that is not in the record ({invented[0]})"
    return ""


def template(x: dict) -> str:
    named = f" Needing attention: {', '.join(x['must'])}." if x["must"] else ""
    return (f"{x['name']} has {x['open']} open findings, {x['late']} past due. {x['closed']} closed after retest "
            f"and {x['exceptions']} under approved exception.{named}")


def gateway(system: str, text: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
                         "max_tokens": 260}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "client-security-delivery-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def draft(state: dict, institution: str, today: date, visitor: str = "", chat=gateway) -> dict:
    x = facts(state, institution, today)
    counts = template(x)
    reason, summary, source = "Model unavailable", counts, "Standard wording (no model)"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt(x), visitor)
            reason = problem(text, x)
            if not reason:
                summary, source = f"{counts}\n\n{text}", label
                reason = ("Counts written from the record. The model text names every critical and high finding, "
                          "adds no number and makes no status claim")
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    body = [f"{x['name']}: security status, {today.isoformat()}", f"Prepared by {x['ciso']}", "", summary, "",
            "Open findings"] + (x["lines"] or ["none"]) + ["", "Incidents"] + (x["incidents"] or ["none"])
    return {"text": "\n".join(body), "source": source, "checked": reason}
