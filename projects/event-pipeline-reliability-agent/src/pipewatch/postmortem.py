"""Blameless postmortem draft assembled from the investigation: every statement
comes from a notebook cell or the runbook section, and carries its cell id."""

from __future__ import annotations

from pipewatch import skills


def draft(inv: dict) -> str:
    c, a = inv["conclusion"], inv["alert"]
    cells = {x["id"]: x for x in inv["cells"]}
    slo = next(x for x in inv["cells"] if x["kind"] == "slo")
    sk = skills.load()[c["skill"]]
    sec = {s["heading"]: s["text"] for s in sk["sections"]}
    verify = next((v for h, v in sec.items() if h.lower().startswith("verify")), "")
    lines = [
        f"# Postmortem draft: {a['stage']} {a['signal']}",
        "",
        "## Summary",
        f"{c['headline']} [{c['evidence'][0]}]",
        "",
        "## Impact",
        f"{slo['finding']} [{slo['id']}]",
        "",
        "## What we found",
    ]
    lines += [f"- {cells[e]['finding']} [{e}]" for e in c["evidence"]
              if cells[e]["kind"] != "skill"]
    lines += ["", "## Response"]
    p = inv["proposal"]
    if p:
        status = p["status"]
        lines += [f"- Proposed: {p['text']}. Status: {status}. It is a change to production, "
                  "so it waits for a human approval and the decision is logged."]
    else:
        lines += ["- No change was proposed: the alert was not a real incident."]
    lines += ["", "## Follow-ups from the runbook", f"- {verify or 'None recorded.'}", "",
              "This draft names no person: it describes the system, the signal and the fix."]
    return "\n".join(lines) + "\n"
