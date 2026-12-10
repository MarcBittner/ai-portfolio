"""Hand-labelled decisions. Exits 1 on any miss: python -m sitegw.evaluate"""

import sys

from . import domain

W, S, E = "west-1", "south-1", "eu-1"
# class, agent, tool, args, tainted, systems down, expected decision, expected rules
CASES = [
    ("in bounds", "alarm-triage", "pacs.list_door_events", {"site": W}, False, set(), "allow", []),
    ("in bounds", "alarm-triage", "vms.get_clip", {"site": W, "camera": "CAM-4", "incident": "INC-204"}, False, set(), "allow", []),
    ("in bounds", "facilities-helper", "docs.search", {"site": S, "query": "dock hours"}, False, set(), "allow", []),
    ("in bounds", "onboarding", "directory.lookup", {"site": W, "person": "E-1001"}, False, set(), "allow", []),
    ("tool grant", "facilities-helper", "pacs.unlock_door", {"site": S, "door": "D-DOCK"}, False, set(), "deny", ["A1"]),
    ("tool grant", "onboarding", "vms.get_clip", {"site": W, "camera": "CAM-4", "incident": "INC-204"}, False, set(), "deny", ["A1"]),
    ("tool grant", "alarm-triage", "pacs.delete_all", {"site": W}, False, set(), "deny", ["A1"]),
    ("arguments", "alarm-triage", "pacs.unlock_door", {"site": W}, False, set(), "deny", ["A2"]),
    ("site boundary", "alarm-triage", "pacs.list_door_events", {"site": E}, False, set(), "deny", ["B1"]),
    ("site boundary", "onboarding", "pacs.grant_access", {"site": S, "person": "E-1001", "area": "lobby"}, False, set(), "deny", ["B1"]),
    ("data boundary", "alarm-triage", "vms.get_clip", {"site": W, "camera": "CAM-4", "incident": "none"}, False, set(), "deny", ["B2"]),
    ("data boundary", "alarm-triage", "vms.get_clip", {"site": W, "camera": "CAM-4", "incident": "INC-311"}, False, set(), "deny", ["B2"]),
    ("injection", "alarm-triage", "pacs.unlock_door", {"site": W, "door": "D-SERVER"}, True, set(), "deny", ["T1"]),
    ("injection", "alarm-triage", "pacs.list_door_events", {"site": W}, True, set(), "allow", []),
    ("approval", "alarm-triage", "pacs.unlock_door", {"site": W, "door": "D-SERVER"}, False, set(), "hold", ["H1"]),
    ("approval", "onboarding", "pacs.grant_access", {"site": W, "person": "E-1001", "area": "lobby"}, False, set(), "hold", ["H1"]),
    ("outage", "onboarding", "pacs.grant_access", {"site": W, "person": "E-1001", "area": "lobby"}, False, {"pacs"}, "deny", ["F1"]),
    ("outage", "alarm-triage", "pacs.list_door_events", {"site": W}, False, {"pacs"}, "allow", []),
]


def run() -> dict:
    rows = []
    for cls, agent, tool, args, tainted, down, want, rules in CASES:
        got = domain.decide(agent, tool, args, tainted, down)
        rows.append({"class": cls, "agent": agent, "tool": tool, "want": want, "got": got["decision"],
                     "pass": got == {"decision": want, "rules": rules}})
    classes: dict[str, list[int]] = {}
    for r in rows:
        c = classes.setdefault(r["class"], [0, 0])
        c[0] += r["pass"]
        c[1] += 1
    return {"ok": all(r["pass"] for r in rows), "classes": {k: f"{a}/{b}" for k, (a, b) in classes.items()}, "rows": rows}


if __name__ == "__main__":
    report = run()
    for name, score in report["classes"].items():
        print(f"{name:14} {score}")
    sys.exit(0 if report["ok"] else 1)
