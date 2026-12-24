"""The note to the business. A model may word it; code checks that every figure and name in it is ours."""
import json
import os
import re
import urllib.request
from datetime import date

from .changes import refuse_if_broken

SYSTEM = ("You write a short note from a data team lead to business colleagues. Plain words, no jargon, "
          "under 150 words. Use only the facts given. Copy figures and names exactly as written. "
          "Add no figure, date, promise or table that is not in the facts. The changes are planned, not done.")
LABEL = "Fixed template (no model)"


def day(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%-d %B %Y") if iso else ""


def facts(plan: dict) -> dict:
    chosen = [i for i in plan["items"] if i["chosen"]]
    bill, after = round(plan["bill"]), round(plan["bill_after"])
    return {
        "bill": f"${bill:,}", "after": f"${after:,}", "saving": f"${bill - after:,}",
        "stops": [i["id"].split(":", 1)[1] for i in chosen if i["kind"] == "stop"],
        "fixes": [(who, i["hours_late"]) for i in chosen if i["kind"] == "fix" for who in i["late_for"]],
        "late": sorted({w for i in plan["items"] if i["kind"] == "fix" and not i["chosen"] for w in i["late_for"]}),
        "asks": [(q["name"], q["owner"], day(q["last_read"])) for q in plan["questions"] if not q["answer"]],
        "kept": [plan["nodes"][n]["name"] for r in plan["readers"] for n in r["nodes"]
                 if (not r["declared"] or r["state"] == "seasonal") and not plan["nodes"].get(n, {"raw": True})["raw"]],
    }


def template(f: dict) -> str:
    lines = [f"The data platform costs {f['bill']} a month. This sprint's work should bring it to {f['after']}, "
             f"{f['saving']} less."]
    lines += [f"{who}: the figures were {late:g} hours later than promised in the last week. "
              "We plan to repair the cause."
              for who, late in f["fixes"]]
    if f["late"]:
        lines.append(f"Not repaired this sprint: {', '.join(f['late'])}. Expect late figures there.")
    if f["stops"]:
        lines.append(f"We plan to stop {', '.join(f['stops'])}. Nobody has read them lately. We keep the tables for "
                     "30 days, so tell us if you need one.")
    lines += [f"{owner}: is {name} still needed? It was last opened on {last}." if last else
              f"{owner}: is {name} still needed? We see no one opening it." for name, owner, last in f["asks"]]
    return "\n\n".join(lines)


def figures(text: str) -> list[str]:
    return re.findall(r"\d+(?:[,.]\d+)*", text)


def problem(text: str, f: dict) -> str:
    if strange := [n for n in figures(text) if n not in figures(template(f))]:
        return f"The model wrote {strange[0]}, a figure that is not in the plan"
    low = text.lower()
    asked = [name for a in f["asks"] for name in a[:2]]
    for need in [f["saving"], *f["stops"], *(x[0] for x in f["fixes"]), *f["late"], *asked]:
        if need.lower() not in low:
            return f"The model left out {need}"
    for kept in f["kept"]:
        if kept.lower() in low:
            return f"The model named {kept}, which stays"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 400}).encode(),
        headers={"content-type": "application/json", "user-agent": "data-stack-sprint-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.loads(r.read(200_000))
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "Language model"


def write(plan: dict, chat=None) -> dict:
    refuse_if_broken(plan)
    f = facts(plan)
    fixed = template(f)
    if not chat and not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": fixed, "source": LABEL, "checked": "No model is connected"}
    try:
        text, label = (chat or gateway)(SYSTEM, f"Facts:\n{fixed}\n\nRewrite these facts as one friendly note.")
    except (OSError, RuntimeError, LookupError, TypeError, AttributeError, ValueError):
        return {"text": fixed, "source": LABEL, "checked": "The model did not answer"}
    if why := problem(text, f):
        return {"text": fixed, "source": LABEL, "checked": f"{why}, so its text was not used"}
    return {"text": text, "source": label,
            "checked": "Its figures are all in the plan and no needed name is missing. Read it before you send it"}
