"""Threat model and approval gate for a proposed fleet change.

Code derives the risk level, the threats, the required approvers and every refusal. A model may only phrase the
summary, and its text is dropped if it states a risk level.
"""

import threading

from supplychain import seed

ROLES = {"human:ines": "security", "human:omar": "fleet", "human:dev.rae": "fleet"}
THREATS = {
    "remote_access": (3, [("Spoofing", "a stolen on-call credential opens a shell next to customer VMs"),
                          ("Elevation of privilege", "a shell on the host sits below the tenant isolation")]),
    "credential_change": (2, [("Tampering", "a new shared secret widens who can administer the host")]),
    "os_update": (1, [("Tampering", "a bad update reaches many hosts at once; a canary set bounds it")]),
    "secure_boot_downgrade": (4, [("Tampering", "unsigned kernel code can load and persist under the tenant VM")]),
}
FORBIDDEN = {"secure_boot_downgrade": "policy: secure boot is never reduced on a pool that hosts customers"}
BLOCKING = {("B", "remote_access"): "FLEET-02", ("B", "credential_change"): "FLEET-02"}


class Board:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.state = {c["id"]: {"approvals": [], "rejections": [], "executed": False, "audit": []}
                      for c in seed.changes()["changes"]}


BOARD = Board()


def _change(cid: str) -> dict:
    return next(c for c in seed.changes()["changes"] if c["id"] == cid)


def threat_model(cid: str, open_findings: set[str]) -> dict:
    c = _change(cid)
    score = sum(THREATS[t][0] for t in c["tags"]) + (0 if c["rollback"] else 1) + (c["pool"] == "B") \
        + c["proposer"].startswith("agent:")
    forbidden = next((FORBIDDEN[t] for t in c["tags"] if t in FORBIDDEN), None)
    level = "forbidden" if forbidden else "high" if score >= 5 else "medium" if score >= 3 else "low"
    approvers = [] if forbidden else ["security", "fleet"] if level in ("high", "medium") else ["fleet"]
    blockers = sorted({f for t in c["tags"] if (f := BLOCKING.get((c["pool"], t))) and f in open_findings})
    threats = [{"category": cat, "threat": txt} for t in c["tags"] for cat, txt in THREATS[t][1]]
    if not c["rollback"]:
        threats.append({"category": "Denial of service", "threat": "no rollback path if the change misbehaves"})
    if c["proposer"].startswith("agent:"):
        threats.append({"category": "Spoofing", "threat": "the proposal came from an agent; a human must own it"})
    return {**c, "score": score, "level": level, "forbidden": forbidden, "required_approvers": approvers,
            "blocked_by": blockers, "threats": threats, "hosts": c.get("hosts", "pool " + c["pool"])}


def view(cid: str, open_findings: set[str], board: Board = BOARD) -> dict:
    tm = threat_model(cid, open_findings)
    with board.lock:
        st = board.state[cid]
        approved = {a["role"] for a in st["approvals"]}
        status = ("denied by policy" if tm["forbidden"] else "rejected" if st["rejections"]
                  else "executed (simulated)" if st["executed"]
                  else "approved" if tm["required_approvers"] and set(tm["required_approvers"]) <= approved
                  else "awaiting approval")
        return {**tm, "status": status, "approvals": list(st["approvals"]), "audit": list(st["audit"])}


def decide(cid: str, approver: str, decision: str, open_findings: set[str], assume_fixed: bool = False,
           board: Board = BOARD) -> dict:
    tm = threat_model(cid, open_findings - ({"FLEET-02"} if assume_fixed else set()))
    role = ROLES.get(approver)
    refusal = None
    if tm["forbidden"]:
        refusal = ("policy_forbidden", tm["forbidden"])
    elif approver.startswith("agent:"):
        refusal = ("agent_cannot_approve", "an agent can propose a change but never approve one")
    elif role is None:
        refusal = ("unknown_approver", f"{approver} is not an approver")
    elif approver == tm["proposer"] and decision == "approve":
        refusal = ("self_approval", "the person who proposed a change cannot approve it")
    elif decision == "approve" and role not in tm["required_approvers"]:
        refusal = ("role_not_required", f"this change needs {' and '.join(tm['required_approvers'])}, not {role}")
    elif decision == "approve" and tm["blocked_by"]:
        refusal = ("blocked_precondition", f"open finding {', '.join(tm['blocked_by'])} must be fixed first")
    with board.lock:
        st = board.state[cid]
        entry = {"approver": approver, "role": role, "decision": decision,
                 "result": refusal[0] if refusal else "recorded"}
        st["audit"].append(entry)
        if not refusal:
            st["approvals" if decision == "approve" else "rejections"].append(entry)
    return {"ok": not refusal, "code": refusal[0] if refusal else "recorded",
            "reason": refusal[1] if refusal else f"{decision} by {role} recorded",
            "change": view(cid, open_findings - ({"FLEET-02"} if assume_fixed else set()), board)}


def execute(cid: str, open_findings: set[str], assume_fixed: bool = False, board: Board = BOARD) -> dict:
    open_findings = open_findings - ({"FLEET-02"} if assume_fixed else set())
    v = view(cid, open_findings, board)
    if v["status"] == "approved" and v["blocked_by"]:
        v = {**v, "status": f"blocked by open finding {', '.join(v['blocked_by'])}"}
    if v["status"] != "approved":
        with board.lock:
            board.state[cid]["audit"].append({"approver": "-", "role": "-", "decision": "execute",
                                              "result": "refused"})
        return {"ok": False, "code": "not_approved", "reason": f"status is '{v['status']}'; nothing was changed",
                "change": view(cid, open_findings, board)}
    with board.lock:
        board.state[cid]["executed"] = True
        board.state[cid]["audit"].append({"approver": "-", "role": "-", "decision": "execute",
                                          "result": "simulated"})
    return {"ok": True, "code": "simulated", "reason": "applied to the simulated fleet only; no real host exists",
            "change": view(cid, open_findings, board)}
