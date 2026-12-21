from __future__ import annotations

from . import llm

SYSTEM = ("You write short, firm, polite messages from a head of engineering to an external development partner. "
          "Restate only the problems given, in order, and ask for confirmation. Do not propose fixes. Three sentences at most. No greeting line, no sign-off.")


def template(issues: list[dict], fixes: list[str]) -> str:
    lines = ["Before we commit this sprint, these need to change:"]
    lines += [f"- {i['text']}" for i in issues[:6]]
    if fixes:
        lines.append("Proposed changes: " + "; ".join(fixes[:6]) + ".")
    lines.append("Please confirm by tomorrow's stand-up and add a written handoff note to each story you take.")
    return "\n".join(lines)


def draft(issues: list[dict], fixes: list[str], visitor: str) -> dict:
    fallback = template(issues, fixes)
    if not issues:
        return {"text": "Sprint plan passes every check. Please confirm capacity and name an internal reviewer per story.", "source": "rules", "label": None, "note": None}
    r = llm.chat(SYSTEM, "Problems:\n" + "\n".join(i["text"] for i in issues[:6]), visitor, 200)
    if r["text"].strip():
        tail = "\n\nProposed changes: " + "; ".join(fixes[:6]) + "." if fixes else ""
        return {"text": r["text"].strip() + tail, "source": "model", "label": r["label"], "note": None}
    return {"text": fallback, "source": "rules", "label": None, "note": r["error"]}
