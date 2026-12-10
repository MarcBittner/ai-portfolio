"""Offline eval: every good message must pass (or the case abstain where expected) and
every bad draft must be caught by the check it was written to test. Exits 1 on any miss."""

from __future__ import annotations

import sys

from gate import domain, engine
from gate.domain import BAD_PROPOSALS, CASES, Rejected


def run() -> dict:
    rows = []
    by_id = {c["id"]: c for c in CASES}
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
        rows.append({"kind": "good message", "id": c["id"], "want": want, "got": got, "ok": want == got})
    classes: dict[str, dict] = {}
    for b in BAD_PROPOSALS:
        failed = [r["id"] for r in domain.results(by_id[b["case"]], b["proposal"]["message"]) if not r["ok"]]
        caught = b["check"] in failed
        rows.append({"kind": "bad draft", "id": b["id"], "want": f"reject ({b['check']})",
                     "got": f"reject ({', '.join(failed)})" if failed else "accept", "ok": caught})
        c = classes.setdefault(b["check"], {"check": b["check"], "caught": 0, "total": 0})
        c["total"] += 1
        c["caught"] += caught
    passed = sum(r["ok"] for r in rows)
    return {"rows": rows, "classes": list(classes.values()), "passed": passed, "total": len(rows),
            "gate": passed == len(rows)}


if __name__ == "__main__":
    res = run()
    for r in res["rows"]:
        print(f"{'ok ' if r['ok'] else 'FAIL'} {r['kind']:13} {r['id']:20} want={r['want']} got={r['got']}")
    for c in res["classes"]:
        print(f"{c['check']:10} {c['caught']}/{c['total']}")
    print(f"{res['passed']}/{res['total']} gate={'pass' if res['gate'] else 'FAIL'}")
    sys.exit(0 if res["gate"] else 1)
