"""Scores the gate, the log rules and the evidence check. It does not score the live model."""
import sys

from . import domain

GATE = [
    ("port-move", False, True, 1),
    ("new-endpoint", False, True, 0),
    ("big-image", False, True, 2),
    ("good", False, False, None),
    ("port-move", True, False, None),
    ("new-endpoint", True, False, None),
    ("big-image", True, False, None),
]

LOGS = [
    ("dial tcp 10.40.0.12:8443: connect: connection timed out", "firewall_blocked"),
    ("HTTP 404 Not Found (server offers /api/v2)", "api_contract"),
    ("write /var/lib/docker: no space left on device", "disk_full"),
    ("deploy@kiosk: Permission denied (publickey).", "ssh_unreachable"),
    ("ui[1]: first screen rendered, API ok", None),
    ("ui[1]: slow response 900 ms, retry succeeded", None),
]

_FAILED = [{"id": "reno-01", "log": "connect: connection timed out"}, {"id": "reno-02", "log": "connect: connection timed out"}]

EVIDENCE = [
    ("right cause, real devices", {"cause": "firewall_blocked", "devices": ["reno-01", "reno-02"]}, True),
    ("wrong cause for these logs", {"cause": "disk_full", "devices": ["reno-01"]}, False),
    ("invented device id", {"cause": "firewall_blocked", "devices": ["reno-99"]}, False),
    ("invented cause", {"cause": "cosmic_rays", "devices": ["reno-01"]}, False),
    ("no evidence cited", {"cause": "firewall_blocked", "devices": []}, False),
]


def run() -> dict:
    rows = []

    def add(cls, case, expected, got):
        rows.append({"class": cls, "case": case, "expected": str(expected), "got": str(got), "pass": expected == got})

    for release, fixed, halted, ring in GATE:
        r = domain.rollout(release, fixed)
        stopped = next((i for i, x in enumerate(r["rings"]) if x["status"] == "rolled back"), None)
        add("health gate", f"{release}{' after fix' if fixed else ''}",
            "passes all rings" if not halted else f"rolls back at ring {ring}",
            "passes all rings" if stopped is None else f"rolls back at ring {stopped}")
    for log, cause in LOGS:
        add("log rules", log[:60], cause, domain.classify(log))
    for name, answer, ok in EVIDENCE:
        add("evidence check", name, "accepted" if ok else "rejected",
            "accepted" if all(c["ok"] for c in domain.verify(answer, _FAILED)) else "rejected")
    summary = {}
    for r in rows:
        s = summary.setdefault(r["class"], {"n": 0, "pass": 0})
        s["n"] += 1
        s["pass"] += r["pass"]
    return {"summary": summary, "rows": rows, "ok": all(r["pass"] for r in rows)}


if __name__ == "__main__":
    report = run()
    for k, s in report["summary"].items():
        print(f"{k:16} {s['pass']}/{s['n']}")
    for r in report["rows"]:
        if not r["pass"]:
            print("FAIL", r)
    sys.exit(0 if report["ok"] else 1)
