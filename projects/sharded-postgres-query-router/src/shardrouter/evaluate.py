"""Offline eval: every case at every shard count, plus the bad proposals and the reshard drill.
Exit code 1 when the gate fails."""

from __future__ import annotations

import sys

from shardrouter.cases import BAD_PROPOSALS, BY_ID, CASES
from shardrouter.data import cluster
from shardrouter.execute import check_proposal
from shardrouter.guard import Rejected
from shardrouter.reshard import rehearse
from shardrouter.router import route

SHARD_COUNTS = (2, 4, 8)


def run() -> dict:
    cases, classes = [], {}
    for c in CASES:
        for n in SHARD_COUNTS:
            r = route(c.sql, n)
            got = r["plan"]["kind"]
            if got == "rewrite" and r["chosen"] is None:
                got = "rewrite_none"
            equal = r["result"]["equal"] if r["result"] else None
            ok = got == c.expect and equal in (True, None) and (equal is True or c.expect in
                                                                 ("blocked", "rewrite_none") or
                                                                 not r["plan"]["executes"])
            cases.append({"case": c.id, "shards": n, "expect": c.expect, "got": got,
                          "equal": equal, "pass": ok})
            s = classes.setdefault(c.expect, {"total": 0, "pass": 0})
            s["total"] += 1
            s["pass"] += ok
    bad = []
    for b in BAD_PROPOSALS:
        try:
            check_proposal(cluster(4), BY_ID[b["case"]].sql, b["scatter"], b["merge"])
            bad.append({"id": b["id"], "label": b["label"], "rejected": False, "reason": ""})
        except Rejected as exc:
            bad.append({"id": b["id"], "label": b["label"], "rejected": True, "reason": str(exc)})
    clean, lossy = rehearse(), rehearse(lose_write=True)
    drill = {"clean_cutover": clean["cutover"], "lost_write_blocked": not lossy["cutover"]}
    passed = sum(x["pass"] for x in cases) + sum(b["rejected"] for b in bad) + sum(drill.values())
    total = len(cases) + len(bad) + len(drill)
    return {"cases": cases, "classes": classes, "bad_proposals": bad, "drill": drill,
            "passed": passed, "total": total, "gate": passed == total}


def main() -> int:
    r = run()
    print(f"{'class':14} pass/total")
    for k, v in r["classes"].items():
        print(f"{k:14} {v['pass']}/{v['total']}")
    for b in r["bad_proposals"]:
        print(f"bad proposal {b['id']:18} rejected={b['rejected']}  {b['reason']}")
    print("reshard drill", r["drill"])
    print(f"{r['passed']}/{r['total']} checks; gate {'PASS' if r['gate'] else 'FAIL'}")
    return 0 if r["gate"] else 1


if __name__ == "__main__":
    sys.exit(main())
