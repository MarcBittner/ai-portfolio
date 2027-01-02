"""The change request: frozen under one fingerprint, approved by someone who did not draw it up."""

import hashlib
import json

from . import calc, hall, sites

AUTHOR = "Electrical design lead (made up)"
SIGNERS = {"head": "You, head of design", "author": AUTHOR + ", who drew it up"}
REASON_LIMIT = 300
REQUESTS = 12


class Refused(Exception):
    pass


def fresh():
    return {"choice": "B", "requests": [], "current": None}


def inputs(cab):
    """Everything the calculation reads: a change to any of it changes the fingerprint."""
    names = ("VOLTS", "POWER_FACTOR", "AMP_LIMIT", "GENERATOR_LIMIT", "UPS_EFFICIENCY", "OUTSIDE_COOLERS",
             "PUMP_SHARE", "FAN_SHARE", "TRANSFORMER_PF", "LITRES_PER_KW_MIN", "WATER_SPEED",
             "BORE_MM", "APPROACH_C", "TYPES", "ROW_PAIRS", "PER_ROW")
    return {"cabinet": cab, "hall": {n: getattr(hall, n) for n in names},
            "lead_weeks": sites.LEAD_WEEKS, "outdoor_c": sites.OUTDOOR_C,
            "east_needs": {k: v.isoformat() for k, v in sites.EAST_NEEDS.items()}}


def draw_up(state, choice):
    cab = hall.CABINETS[choice]
    study = calc.study(cab)
    frozen = {"from_revision": 7, "to_revision": 8, "inputs": inputs(cab),
              "result": {"cabinets": study["cabinets"], "sizes": study["sizes"],
                         "sites": sites.lines(cab, study)}}
    text = json.dumps(frozen, sort_keys=True, separators=(",", ":"))
    fingerprint = hashlib.sha256(text.encode()).hexdigest()
    state["choice"] = choice
    for request in state["requests"]:
        if request["fingerprint"] == fingerprint and request["status"] != "sent back":
            state["current"] = request["number"]
            return request
    if len(state["requests"]) >= REQUESTS:
        raise Refused("Press Reset sample data to draw up more requests.")
    request = {"number": f"CR-{len(state['requests']) + 1:03d}", "choice": choice, "figures": dict(cab),
               "fingerprint": fingerprint, "status": "open", "reason": None, "drawn_by": AUTHOR,
               "date": sites.TODAY.isoformat()}
    state["requests"].append(request)
    state["current"] = request["number"]
    return request


def find(state, number):
    return next((r for r in state["requests"] if r["number"] == number), None)


def approved(state):
    return next((r for r in state["requests"] if r["status"] == "approved"), None)


def decide(state, body):
    request = find(state, body.get("number"))
    if not request:
        raise Refused("There is no such change request. Check the hall first.")
    if body.get("figures") != request["figures"] or body.get("fingerprint") != request["fingerprint"]:
        raise Refused("A figure differs from what this request froze. A changed figure makes a new request.")
    if body.get("signer") != "head":
        raise Refused("Refused: the person who drew it up cannot approve it.")
    if request["status"] != "open":
        raise Refused(f"{request['number']} is already {request['status']}.")
    decision = body.get("decision")
    if decision == "approve":
        stands = approved(state)
        if stands:
            raise Refused(f"Revision 8 already stands with {stands['number']}. "
                          "Press Reset sample data to decide again.")
        request["status"] = "approved"
    elif decision == "send_back":
        reason = body.get("reason")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > REASON_LIMIT:
            raise Refused(f"Sending back needs a reason of 1 to {REASON_LIMIT} characters.")
        request["status"], request["reason"] = "sent back", reason.strip()
    else:
        raise Refused("Choose Approve or Send back.")
    return request
