"""One-command eval: python -m lifecycle_desk.evaluate. Exit 1 if the gate misses a label or the agent is unmeasured."""

from __future__ import annotations

import sys
from collections import defaultdict

from lifecycle_desk.data import RELEASES
from lifecycle_desk.engine import agent, decide


def report() -> dict:
    per = defaultdict(lambda: {"n": 0, "gate_ok": 0, "agent_ok": 0})
    for rel in RELEASES:
        row = per[rel["label"]]
        row["n"] += 1
        row["gate_ok"] += decide(rel)["verdict"] == rel["label"]
        row["agent_ok"] += agent(rel)["proposal"] == rel["label"]
    classes = {k: dict(v) for k, v in sorted(per.items())}
    n = sum(v["n"] for v in classes.values())
    gate_ok = sum(v["gate_ok"] for v in classes.values())
    agent_ok = sum(v["agent_ok"] for v in classes.values())
    return {"classes": classes, "n": n, "gate_correct": gate_ok, "agent_correct": agent_ok, "gate": gate_ok == n}


def main() -> int:
    r = report()
    print(f"{'label':10} {'n':>3} {'gate':>6} {'agent alone':>12}")
    for k, v in r["classes"].items():
        print(f"{k:10} {v['n']:>3} {v['gate_ok']:>6} {v['agent_ok']:>12}")
    print(f"total {r['n']}: gate {r['gate_correct']}/{r['n']}, agent alone {r['agent_correct']}/{r['n']}; gate {'PASS' if r['gate'] else 'FAIL'}")
    return 0 if r["gate"] else 1


if __name__ == "__main__":
    sys.exit(main())
