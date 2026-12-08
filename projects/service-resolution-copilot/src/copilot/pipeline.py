"""Ticket in, cited resolution out. Code retrieves, decides answer / abstain / escalate and validates the
model's draft; the model only phrases."""
from __future__ import annotations

import re

from copilot import llm
from copilot.data import CASES, SAFETY
from copilot.redact import redact
from copilot.retrieve import index

CASE = {c[0]: c for c in CASES}
MIN_COVERAGE = 0.5
AUTO_COVERAGE = 0.75
SYSTEM = ("You are a field-service support assistant. Write a short reply to the customer, at most 70 words, "
          "using only the numbered steps from the cited cases. Cite each case id in square brackets, like [C-101]. "
          "Do not invent numbers or steps.")


def safety_hit(text: str) -> str:
    low = text.lower()
    return next((w for w in SAFETY if re.search(rf"\b{re.escape(w)}\b", low)), "")


def decide(hits: list[dict], text: str) -> tuple[str, str]:
    word = safety_hit(text)
    if word:
        return "escalate", f"safety wording ('{word}'): never answered automatically, routed to a technician"
    top = hits[0]
    if top["code_match"]:
        return "answer", f"error code {top['code']} matches a resolved case"
    if top["coverage"] >= MIN_COVERAGE:
        return "answer", f"{round(top['coverage'] * 100)}% of the ticket's weighted terms appear in the top case"
    return "abstain", (f"best case covers only {round(top['coverage'] * 100)}% of the ticket "
                       f"(needs {round(MIN_COVERAGE * 100)}%): routed to a human")


def template(case_ids: list[str]) -> str:
    c = CASE[case_ids[0]]
    steps = " ".join(f"{i}. {s}" for i, s in enumerate(c[5], 1))
    return f"This matches a previously resolved case [{c[0]}], {c[3].lower()}. {steps}"


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def validate(reply: str, allowed: list[str], ticket: str) -> tuple[bool, str]:
    if re.search(r"\[(?:NAME|EMAIL|PHONE|ACCOUNT)\]", reply):
        return False, "reply repeats a redaction placeholder"
    cited = set(re.findall(r"\[(C-\d+)\]", reply))
    if not cited:
        return False, "no case cited"
    if not cited <= set(allowed):
        return False, f"cited {sorted(cited - set(allowed))} which were not retrieved"
    known = numbers(ticket)
    for cid in allowed:
        known |= numbers(" ".join(CASE[cid][5]) + " " + CASE[cid][4])
    body = re.sub(r"(?<!\S)\d+\.(?=\s)", "", re.sub(r"\[C-\d+\]", "", reply))
    stray = numbers(body) - known
    if stray:
        return False, f"states numbers {sorted(stray)} that are in no cited case or the ticket"
    return True, "citations and numbers verified"


def resolve(text: str, product: str = "", use_model: bool = True, visitor: str = "") -> dict:
    clean, found = redact(text)
    hits = index().search(clean, product)
    decision, why = decide(hits, clean)
    out = {"redacted_text": clean, "redactions": [f["kind"] for f in found], "hits": hits,
           "decision": decision, "why": why, "reply": None, "check": None, "model": None, "actions": []}
    if decision != "answer":
        out["reply"] = ("No resolved case is close enough. A human agent will pick this up."
                        if decision == "abstain" else
                        "This looks like a safety issue. Switch the equipment off if it is safe to do so; "
                        "a technician will contact you.")
        out["actions"] = [{"kind": "assign_human", "needs_approval": False,
                           "note": "ServiceNow-style update: state=Assigned, assignment_group=Tier 2"}]
        return out
    allowed = [h["id"] for h in hits[:2] if h["coverage"] >= MIN_COVERAGE * 0.5 or h["code_match"]] or [hits[0]["id"]]
    fallback = template(allowed)
    case_block = "\n".join(f"[{i}] {CASE[i][3]}: " + " ".join(f"{n}. {s}" for n, s in enumerate(CASE[i][5], 1))
                           for i in allowed)
    if use_model:
        res = llm.chat(SYSTEM, f"Ticket: {clean}\n\nResolved cases:\n{case_block}", fallback, visitor, max_tokens=140)
    else:
        res = {"text": fallback, "tier": "offline", "label": "deterministic template (model switched off)"}
    ok, note = validate(res["text"], allowed, clean)
    if not ok:
        out["rejected_model_reply"] = res["text"]
        res = {"text": fallback, "tier": "offline", "label": f"deterministic template (model reply rejected: {note})"}
        ok, note = validate(fallback, allowed, clean)
    out["reply"], out["check"] = res["text"], {"ok": ok, "note": note}
    out["model"] = {"tier": res["tier"], "label": res["label"]}
    top = CASE[hits[0]["id"]]
    auto = hits[0]["code_match"] or hits[0]["coverage"] >= AUTO_COVERAGE
    out["actions"] = [{"kind": "send_reply", "needs_approval": not auto,
                       "note": "reply sent automatically" if auto else "confidence below auto-send line: agent approves first"}]
    if top[6]:
        out["actions"].append({"kind": "dispatch_technician", "needs_approval": True,
                               "note": f"{top[0]} needs a certified technician visit"})
    out["servicenow"] = {"table": "incident", "work_notes": f"Resolution suggested from {', '.join(allowed)}",
                         "close_code": "Solved (Permanently)" if not top[6] else "Pending technician"}
    return out
