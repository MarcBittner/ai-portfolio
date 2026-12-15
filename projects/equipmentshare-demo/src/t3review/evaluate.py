"""Offline gate: every team with a clear slow stage must verify, the balanced team must abstain, every bad proposal (six, on Telematics ingest) must be rejected. Exits 1 on failure."""

from __future__ import annotations

import sys

from t3review import metrics, proposals, seed
from t3review.metrics import Rejected

EXPECT_ABSTAIN = {"fleet-service"}


def run() -> dict:
    rows = []
    for t in seed.TEAMS:
        m = metrics.measure(seed.HISTORY[t["id"]])
        det = metrics.deterministic(m)
        if det is None:
            got = "abstain"
        else:
            try:
                metrics.verify(m, det)
                got = "accept"
            except Rejected:
                got = "reject"
        want = "abstain" if t["id"] in EXPECT_ABSTAIN else "accept"
        rows.append({"kind": "team", "id": t["id"], "want": want, "got": got, "ok": want == got})
    m = metrics.measure(seed.HISTORY["telematics-ingest"])
    for b in proposals.bad_for("telematics-ingest"):
        try:
            metrics.verify(m, b["proposal"])
            got = "accept"
        except Rejected:
            got = "reject"
        rows.append({"kind": "bad proposal", "id": b["id"], "want": "reject", "got": got, "ok": got == "reject"})
    passed = sum(r["ok"] for r in rows)
    return {"rows": rows, "passed": passed, "total": len(rows), "gate": passed == len(rows)}


if __name__ == "__main__":
    res = run()
    for r in res["rows"]:
        print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['kind']:13} {r['id']:36} want={r['want']} got={r['got']}")
    print(f"{res['passed']}/{res['total']} gate={'pass' if res['gate'] else 'FAIL'}")
    sys.exit(0 if res["gate"] else 1)
