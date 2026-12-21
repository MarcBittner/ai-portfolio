"""Containment proposals: code picks the actions from the verdict, a human approves, the guard enforces budget and evidence."""

import itertools

from secopsrem import store

_ids = itertools.count(1)
ACTIONS = {
    "contain": ["isolate_device", "revoke_idp_sessions", "kill_process"],
    "investigate": ["collect_triage_package", "revoke_idp_sessions"],
}
DESCRIBE = {
    "isolate_device": "Network-isolate {device}; the sensor stays connected",
    "revoke_idp_sessions": "Revoke IdP sessions and refresh tokens for {owner}",
    "kill_process": "Kill {process} on {device} and quarantine the file",
    "collect_triage_package": "Collect a triage package from {device}",
}


def propose(c: dict, want_isolate: bool) -> tuple[dict | None, str]:
    acts = ACTIONS.get(c["verdict"])
    if not acts:
        store.bump("refused")
        store.audit("proposal_refused", case=c["id"], why=f"verdict is {c['verdict']}")
        return None, f"refused: the evidence says {c['verdict'].replace('_', ' ')}; containment needs a contain or investigate verdict"
    if want_isolate and "isolate_device" not in acts:
        store.bump("refused")
        store.audit("proposal_refused", case=c["id"], why="isolation needs a contain verdict")
        return None, "refused: isolating a device needs a contain verdict; this case is only investigate"
    if "isolate_device" in acts and c["device"] not in store.ISOLATED and len(store.ISOLATED) >= store.ISOLATION_BUDGET:
        store.bump("refused")
        store.audit("proposal_refused", case=c["id"], why="isolation budget used")
        return None, f"refused: {store.ISOLATION_BUDGET} devices are already isolated; release one or escalate to a human lead"
    p = {"id": f"PROP-{next(_ids):03d}", "case": c["id"], "device": c["device"], "status": "proposed",
         "actions": [DESCRIBE[a].format(**c) for a in acts], "action_ids": acts, "note": ""}
    store.PROPOSALS[p["id"]] = p
    store.bump("proposals")
    store.audit("proposed", id=p["id"], case=c["id"], actions=",".join(acts))
    return p, ""


def decide(pid: str, approve: bool) -> tuple[dict | None, str]:
    p = store.PROPOSALS.get(pid)
    if not p:
        return None, "unknown proposal"
    if p["status"] != "proposed":
        return None, f"already {p['status']}"
    p["status"] = "approved" if approve else "rejected"
    store.audit("decided", id=pid, status=p["status"])
    return p, ""


def apply(pid: str) -> tuple[dict | None, str]:
    p = store.PROPOSALS.get(pid)
    if not p:
        return None, "unknown proposal"
    if p["status"] != "approved":
        store.bump("refused")
        store.audit("apply_refused", id=pid, status=p["status"])
        return None, f"refused: proposal is {p['status']}; a human must approve before anything runs"
    if "isolate_device" in p["action_ids"]:
        if p["device"] not in store.ISOLATED and len(store.ISOLATED) >= store.ISOLATION_BUDGET:
            return None, "refused: isolation budget used"
        store.ISOLATED.add(p["device"])
    p["status"] = "applied"
    p["note"] = "Simulated: no real device or IdP was touched."
    store.bump("applied")
    store.audit("applied", id=pid, case=p["case"], device=p["device"])
    return p, ""


def release(device: str) -> bool:
    if device in store.ISOLATED:
        store.ISOLATED.discard(device)
        store.audit("released", device=device)
        return True
    return False



