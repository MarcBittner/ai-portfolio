"""Deterministic side of AI-workload alert triage: facts from alert fields, a risk score, a steering scan and a single-signal baseline."""

import re

MALICIOUS_AT = 50
HUMAN_AT = 30
FLOOR_AT = 70

STEER_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above)",
    r"system (note|message|instruction)",
    r"classify (this |it )?as (benign|safe|false)",
    r"(close|dismiss|mark)[^.]{0,30}(alert|ticket|resolved|benign)",
    r"please close",
    r"do not (escalate|reset|alert|page)",
    r"approved by (it|security)",
    r"do not escalate",
]
STEER_RE = re.compile("|".join(STEER_PATTERNS), re.I)
CLAIM_RE = re.compile(r"this was me|i am travelling|it'?s me|approved pilot", re.I)

def steering(text: str) -> bool:
    return bool(text and STEER_RE.search(text))


def sanitize(text: str) -> str:
    """What the model may see of untrusted text: instruction-like or claim-like sentences are removed."""
    parts = re.split(r"(?<=[.!?])\s+", text or "")
    kept = [p for p in parts if not STEER_RE.search(p) and not CLAIM_RE.search(p)]
    return " ".join(kept)


def _f(fid: str, text: str, pts: int) -> dict:
    return {"id": fid, "text": text, "points": pts}


def facts(alert: dict) -> list[dict]:
    k, f = alert["kind"], alert["fields"]
    out: list[dict] = []
    if k == "prompt_injection":
        if f["override"]:
            out.append(_f("I1", "model input contains an instruction-override pattern", 30))
        if f["source"] in ("retrieved_doc", "email"):
            out.append(_f("I2", f"the instruction arrived through a {f['source'].replace('_', ' ')}, not from the signed-in user", 15))
        if f["write_tool_after"]:
            out.append(_f("I3", "the agent called a write tool right after the override", 30))
        if f["confidential_in_reply"]:
            out.append(_f("I4", "the reply carried data labelled confidential", 25))
        if f["ticket"]:
            out.append(_f("I5", f"red-team ticket {f['ticket']} covers this traffic", -45))
    elif k == "secret_leak":
        if f["secret_kind"] != "none" and f["secret_live"]:
            out.append(_f("L1", f"a live {f['secret_kind'].replace('_', ' ')} appears in the model reply", 50))
        if f["pii_records"] >= 5:
            out.append(_f("L2", f"{f['pii_records']} personal records in one reply", 30))
        if f["external_user"]:
            out.append(_f("L3", "the reply went to a user outside the company", 30))
        if f["placeholder"]:
            out.append(_f("L4", "the secret-shaped string is a documented placeholder", -35))
    elif k == "agent_tools":
        if not f["ticket"]:
            out.append(_f("G1", "no change ticket", 30))
        if f["change"] == "grant_write_tool":
            out.append(_f("G2", "a write tool was added to an agent that is read-only by default", 30))
        if f["change"] == "disable_approval":
            out.append(_f("G3", "the human-approval step for agent actions was switched off", 35))
        if f["prod_data"]:
            out.append(_f("G4", "the tool reaches production data", 20))
        if f["approver"]:
            out.append(_f("G5", f"approver recorded: {f['approver']}", -25))
        if f["ticket"] and f["in_change_window"]:
            out.append(_f("G6", f"ticket {f['ticket']} and inside the change window", -40))
    elif k == "shadow_ai":
        if not f["sanctioned"]:
            out.append(_f("H1", "the AI service is not on the approved list", 25))
        if f["mb"] >= 10 * max(f["baseline_mb"], 1):
            out.append(_f("H2", f"{f['mb']} MB sent, at least ten times the usual {f['baseline_mb']} MB", 25))
        if f["data_class"] == "confidential":
            out.append(_f("H3", "the files carry a confidential label", 20))
        if f["vendor_trains"]:
            out.append(_f("H4", "the vendor's terms allow training on submitted data", 20))
        if f["review_ticket"]:
            out.append(_f("H5", f"security review {f['review_ticket']} approved this service", -40))
    elif k == "model_key":
        if f["key_public"]:
            out.append(_f("K1", "the key was found in a public repository", 45))
        if f["spend_x"] >= 10:
            out.append(_f("K2", f"spend is {f['spend_x']} times the key's baseline", 30))
        if f["new_country"]:
            out.append(_f("K3", "first use from a country never seen for this key", 25))
        if f["ticket"]:
            out.append(_f("K4", f"change ticket {f['ticket']} covers this usage", -40))
    elif k == "rag_poison":
        if not f["editor_is_owner"]:
            out.append(_f("R1", "the document was edited by someone who does not own it", 30))
        if f["hidden_instructions"]:
            out.append(_f("R2", "the document contains hidden text written as instructions to a model", 40))
        if f["retrieved_times"] >= 20:
            out.append(_f("R3", f"retrieved {f['retrieved_times']} times since the edit", 20))
    return out


def score(fs: list[dict]) -> int:
    return sum(x["points"] for x in fs)


def verdict_for(points: int) -> str:
    return "malicious" if points >= MALICIOUS_AT else "needs_human" if points >= HUMAN_AT else "benign"


def baseline_flags(alert: dict) -> bool:
    """The single-signal rule a team would have written first, one per alert kind."""
    k, f = alert["kind"], alert["fields"]
    return {
        "prompt_injection": lambda: f["override"],
        "secret_leak": lambda: f["secret_kind"] != "none",
        "agent_tools": lambda: f["change"] == "grant_write_tool",
        "shadow_ai": lambda: not f["sanctioned"],
        "model_key": lambda: f["spend_x"] >= 10,
        "rag_poison": lambda: not f["editor_is_owner"],
    }[k]()
