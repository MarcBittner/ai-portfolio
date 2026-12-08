"""Phone-menu navigation. The navigator sees only the prompt TEXT a caller would hear; the menu graph is the payer's."""
from __future__ import annotations

import re
from typing import Any

from .data import CALL_TYPES, CLINIC, PAYERS

_AVOID = {"member": -20, "pharmac": -20, "spanish": -20, "espanol": -20, "repeat": -20, "new": -20, "submit": -20, "request": -20, "appeal": -20, "payment": -20, "other": -8}


def _sentences(prompt: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", prompt) if s.strip()]


def parse_menu(prompt: str) -> list[tuple[str, str]]:
    out = []
    for s in _sentences(prompt):
        m = re.search(r"\b(?:press|oprima) (\d)\b", s, re.I)
        if m:
            out.append((m.group(1), s))
    return out


def score(label: str, goal_terms: list[str]) -> int:
    low = label.lower()
    s = 5 if ("provider" in low or "office staff" in low) else (4 if "agree" in low else 0)
    for t in goal_terms:
        if t in low:
            s += 10 + len(t.split()) * 5
            break
    for w, p in _AVOID.items():
        if w in low and not (w == "member" and "provider" in low):
            s += p
    return s


def parse_speech_options(prompt: str) -> list[str]:
    m = re.search(r"for example (.+?)\.?$", prompt, re.I)
    return [p.strip() for p in re.split(r",\s*(?:or\s+)?|\s+or\s+", m.group(1)) if p.strip()] if m else []


def collect_field(prompt: str) -> str | None:
    low = prompt.lower()
    if re.search(r"\bn p i\b|\bnpi\b", low):
        return "npi"
    if re.search(r"member i ?d", low):
        return "member_id"
    if "date of birth" in low:
        return "dob"
    return None


def navigate(payer_id: str, call_type: str, identity: dict[str, str]) -> dict[str, Any]:
    payer = PAYERS[payer_id]
    terms = CALL_TYPES[call_type]["goal_terms"]
    node_id, t, events, held, misroutes, steps = payer["root"], 0, [], 0, 0, 0
    sent: list[str] = []
    while steps < 20:
        steps += 1
        n = payer["nodes"][node_id]
        kind = n["type"]
        if kind == "rep":
            events.append({"t_s": t, "kind": "connected", "text": "A representative answers."})
            return {"connected": True, "events": events, "hold_s": held, "misroutes": misroutes, "sent_fields": sent, "wait_budget_s": t}
        events.append({"t_s": t, "kind": "heard", "text": n["prompt"]})
        if kind == "misroute":
            events.append({"t_s": t, "kind": "fail", "text": "Wrong queue; the agent hangs up and flags the call."})
            return {"connected": False, "events": events, "hold_s": held, "misroutes": misroutes + 1, "sent_fields": sent, "wait_budget_s": t}
        if kind == "hold":
            held += n["wait_s"]
            t += n["wait_s"]
            events.append({"t_s": t, "kind": "hold", "text": f"Holds {n['wait_s'] // 60} min (logical clock, no real wait)."})
            node_id = n["next"]
        elif kind == "collect":
            f = collect_field(n["prompt"])
            if f is None or f not in identity:
                events.append({"t_s": t, "kind": "fail", "text": "Asked for data the agent will not give; pressing 0."})
                return {"connected": False, "events": events, "hold_s": held, "misroutes": misroutes + 1, "sent_fields": sent, "wait_budget_s": t}
            sent.append(f)
            events.append({"t_s": t, "kind": "entered", "text": f"Keys in the {f.replace('_', ' ')} (value withheld from this log)."})
            node_id = n["next"]
        elif kind == "speech":
            opts = parse_speech_options(n["prompt"])
            pick = max(opts, key=lambda o: score(o, terms), default=None)
            if pick is None or score(pick, terms) < 4:
                return {"connected": False, "events": events, "hold_s": held, "misroutes": misroutes, "sent_fields": sent, "wait_budget_s": t}
            events.append({"t_s": t, "kind": "said", "text": f'Says "{pick}".'})
            node_id = n["options"][pick]
        else:
            opts = parse_menu(n["prompt"])
            ranked = sorted(opts, key=lambda o: -score(o[1], terms))
            if not ranked or score(ranked[0][1], terms) < 4:
                events.append({"t_s": t, "kind": "fail", "text": "No option matches the goal."})
                return {"connected": False, "events": events, "hold_s": held, "misroutes": misroutes, "sent_fields": sent, "wait_budget_s": t}
            key = ranked[0][0]
            events.append({"t_s": t, "kind": "pressed", "text": f"Presses {key} ({ranked[0][1].rstrip('.')})"})
            node_id = n["options"][key]
    return {"connected": False, "events": events, "hold_s": held, "misroutes": misroutes, "sent_fields": sent, "wait_budget_s": t}


def identity_for(patient: dict[str, str]) -> dict[str, str]:
    return {"npi": CLINIC["npi"], "member_id": patient["member_id"], "dob": patient["dob"]}
