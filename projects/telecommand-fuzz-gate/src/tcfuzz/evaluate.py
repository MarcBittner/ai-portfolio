"""One cell per (release, defect): the gate must report planted defects and nothing else."""

from __future__ import annotations

import sys

from tcfuzz import fuzzer, gate
from tcfuzz import target as t


def report() -> dict:
    rows = {d: {"defect": d, "planted": 0, "found": 0, "clean": 0, "false_alarms": 0} for d in t.DEFECTS}
    replays_ok = replays = 0
    for release, spec in t.RELEASES.items():
        result = gate.run(release)
        for d, row in rows.items():
            reported = d in result["live_defects"]
            if d in spec["defects"]:
                row["planted"] += 1
                row["found"] += reported
            else:
                row["clean"] += 1
                row["false_alarms"] += reported
        for f in result["findings"]:
            replays += 1
            replays_ok += t.replay(release, [bytes.fromhex(h) for h in f["frames"]])["fault"] == f["defect"]
    baseline = fuzzer.random_bytes_campaign("1.0")
    ok = all(r["found"] == r["planted"] and not r["false_alarms"] for r in rows.values()) and replays_ok == replays
    return {"rows": list(rows.values()), "reproducers_replayed": replays_ok, "reproducers": replays,
            "baseline_found": len(baseline["defects_found"]), "baseline_rejected": baseline["rejected_at_checksum"],
            "baseline_budget": baseline["budget"],
            "structured_found": len(gate.run("1.0")["findings"]), "total_defects": len(t.DEFECTS), "passed": ok}


def main() -> int:
    r = report()
    print(f"{'defect':22}{'found/planted':>15}{'false alarms/clean':>21}")
    for row in r["rows"]:
        print(f"{row['defect']:22}{row['found']:>7}/{row['planted']:<7}{row['false_alarms']:>12}/{row['clean']}")
    print(f"reproducers that replay: {r['reproducers_replayed']}/{r['reproducers']}")
    print(f"release 1.0: structure-aware {r['structured_found']}/{r['total_defects']}, "
          f"random bytes {r['baseline_found']}/{r['total_defects']} ({r['baseline_rejected']}/{r['baseline_budget']} "
          "stopped at the checksum)")
    print("PASS" if r["passed"] else "FAIL")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
