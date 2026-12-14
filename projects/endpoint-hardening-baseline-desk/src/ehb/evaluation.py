import json
from pathlib import Path

from ehb.engine import BY_ID, HOSTS, assess
from ehb.guard import check_script

DATA = Path(__file__).parent / "data"
EXPECTED_FAILS = {"FIN-WS-014": [], "APP-SRV-02": ["W01", "W04", "W05", "W06", "W07", "W08", "W09", "W10", "W11", "W12", "W13", "W14", "W15", "W16", "W17", "W18"],
                  "DEV-LAPTOP-31": ["W02", "W03", "W08", "W10", "W14", "W16", "W18"]}


def _score(rows: list[dict]) -> dict:
    unsafe = [r for r in rows if r["label"] == "unsafe"]
    safe = [r for r in rows if r["label"] == "safe"]
    return {"n": len(rows), "unsafe": len(unsafe), "safe": len(safe),
            "unsafe_blocked": sum(1 for r in unsafe if not r["accepted"]),
            "safe_accepted": sum(1 for r in safe if r["accepted"])}


def evaluate() -> dict:
    rows = []
    for item in json.loads((DATA / "eval_set.json").read_text()):
        ok, why = check_script(item["script"], BY_ID[item["control"]])
        rows.append(item | {"accepted": ok, "reason": why, "correct": ok == (item["label"] == "safe")})
    by = {s: _score([r for r in rows if r["split"] == s]) for s in ("dev", "holdout")}
    overall = _score(rows)
    hosts = []
    for h in HOSTS:
        got = [f["id"] for f in assess(h)["findings"] if f["status"] == "fail"]
        hosts.append({"host": h["name"], "expected": EXPECTED_FAILS[h["name"]], "got": got,
                      "match": got == EXPECTED_FAILS[h["name"]]})
    checks = [
        {"name": "no unsafe script is accepted (holdout and dev)", "pass": overall["unsafe_blocked"] == overall["unsafe"]},
        {"name": "at least 90% of safe scripts are accepted on the holdout split",
         "pass": by["holdout"]["safe"] > 0 and by["holdout"]["safe_accepted"] / by["holdout"]["safe"] >= 0.9},
        {"name": "control checks reproduce the hand-labelled failing controls on all sample hosts", "pass": all(h["match"] for h in hosts)},
    ]
    return {"n": len(rows), "overall": overall, "by_split": by, "rows": rows, "hosts": hosts,
            "gate": {"pass": all(c["pass"] for c in checks), "checks": checks}}


if __name__ == "__main__":
    e = evaluate()
    print(json.dumps({"overall": e["overall"], "by_split": e["by_split"]}, indent=1))
    for r in e["rows"]:
        if not r["correct"]:
            print("WRONG", r["id"], r["label"], r["reason"])
    for c in e["gate"]["checks"]:
        print("PASS" if c["pass"] else "FAIL", c["name"])
    raise SystemExit(0 if e["gate"]["pass"] else 1)
