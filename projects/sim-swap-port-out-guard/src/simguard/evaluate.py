"""Offline eval: every case's deterministic answer must verify (or abstain where expected)
and every bad proposal must be rejected. Exits 1 if the gate fails."""

from __future__ import annotations

import sys

from simguard import domain, engine
from simguard.domain import BAD_PROPOSALS, CASES, Rejected


def run() -> dict:
    rows = []
    for c in CASES:
        det = domain.deterministic(c)
        want = "abstain" if c["id"] in domain.ABSTAIN else "accept"
        if det is None:
            got = "abstain"
        else:
            try:
                engine.check(c, det)
                got = "accept"
            except Rejected:
                got = "reject"
        rows.append({"kind": "case", "id": c["id"], "want": want, "got": got, "ok": want == got})
    by_id = {c["id"]: c for c in CASES}
    for b in BAD_PROPOSALS:
        try:
            engine.check(by_id[b["case"]], b["proposal"])
            got = "accept"
        except Rejected:
            got = "reject"
        rows.append({"kind": "bad proposal", "id": b["id"], "want": "reject", "got": got,
                     "ok": got == "reject"})
    passed = sum(r["ok"] for r in rows)
    return {"rows": rows, "passed": passed, "total": len(rows), "gate": passed == len(rows)}


if __name__ == "__main__":
    res = run()
    for r in res["rows"]:
        print(f"{'ok ' if r['ok'] else 'FAIL'} {r['kind']:13} {r['id']:28} want={r['want']} got={r['got']}")
    print(f"{res['passed']}/{res['total']} gate={'pass' if res['gate'] else 'FAIL'}")
    sys.exit(0 if res["gate"] else 1)
