"""Per-class checks on runs with planted faults. A regression gate, not a measure of real-world accuracy."""

from __future__ import annotations

from rundesk import agent, feeds, history
from rundesk.detect import detect
from rundesk.merge import merge

EXPECTED = {"agitation_drop": ("do", "low"), "jacket_control_fault": ("temp", "high"),
            "feed_not_delivered": ("glucose", "low"), "probe_fault": ("ph", "flat")}
SEEDS = range(3000, 3040)


def detection() -> list[dict]:
    table = []
    for fault in [*EXPECTED, None]:
        passed = total = 0
        for seed in SEEDS:
            planted = (fault, 60 + seed % 100) if fault else None
            alerts = detect(f"R{seed}", merge(seed, feeds.generate(seed, planted))["points"])
            got = {(a["signal"], a["kind"], a["cause"]) for a in alerts}
            want = {(*EXPECTED[fault], fault)} if fault else set()
            total += 1
            passed += got == want
        table.append({"class": fault or "clean run (no alert)", "passed": passed, "total": total})
    return table


def guard() -> list[dict]:
    a = history.runs()["R2041"]["alerts"][0]
    row = a["evidence"][0]["row"]
    good = {"cause": a["cause"], "explanation": f"Dissolved oxygen fell to {a['value']:g}, see {row}.", "rows": [row]}
    cases = {
        "supported answer is accepted": (good, False),
        "invented row id is rejected": ({**good, "rows": ["BR-2041-999"]}, True),
        "invented number is rejected": ({**good, "explanation": "Oxygen fell to 3.7 percent."}, True),
        "wrong cause is rejected": ({**good, "cause": "feed_not_delivered"}, True),
        "answer with no citation is rejected": ({**good, "explanation": "Oxygen fell.", "rows": []}, True),
    }
    return [{"class": name, "passed": int(bool(agent.check(a, ans)) == reject), "total": 1} for name, (ans, reject) in cases.items()]


def run() -> dict:
    table = detection() + guard()
    return {"table": table, "gate": "pass" if all(r["passed"] == r["total"] for r in table) else "fail"}


if __name__ == "__main__":
    result = run()
    for r in result["table"]:
        print(f"{r['class']:42s} {r['passed']}/{r['total']}")
    print("gate:", result["gate"])
    raise SystemExit(result["gate"] != "pass")
