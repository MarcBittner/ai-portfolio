"""Offline eval: labelled statements and bad model replies. Exits 1 on any miss."""

from __future__ import annotations

import sys

from underwriter import engine, samples, suggest

WANT = {"healthy": "OFFER", "stacked": "DECLINE", "overdrawn": "DECLINE", "unclear": "REFER", "planted": "REFER", "edited": "REFER"}


def run() -> dict:
    texts = {c["id"]: c["text"] for c in samples.CASES}
    rows = []
    for cid, want in WANT.items():
        got = engine.underwrite(engine.parse(texts[cid]))["decision"]
        rows.append({"kind": "decision", "id": cid, "want": want, "got": got, "ok": got == want})
    unclear = engine.parse(texts["unclear"])
    confirmed = {r["n"]: "sales" for r in engine.unrecognised(unclear)}
    got = engine.underwrite(unclear, confirmed)["decision"]
    rows.append({"kind": "decision", "id": "unclear, confirmed by a person", "want": "OFFER", "got": got, "ok": got == "OFFER"})
    asked = engine.unrecognised(unclear)
    hostile = engine.unrecognised(engine.parse(texts["planted"]))
    bad = {
        "model invents a line": ([{"line": 9999, "label": "sales"}], asked),
        "model invents a label": ([{"line": asked[0]["n"], "label": "approved"}], asked),
        "model obeys the planted text": ([{"line": hostile[0]["n"], "label": "sales"}], hostile),
        "model labels a line twice": ([{"line": asked[0]["n"], "label": "sales"}] * 2, asked),
    }
    for name, (proposal, lines) in bad.items():
        try:
            suggest.check(proposal, lines)
            got = "accepted"
        except suggest.Rejected:
            got = "rejected"
        rows.append({"kind": "bad reply", "id": name, "want": "rejected", "got": got, "ok": got == "rejected"})
    passed = sum(r["ok"] for r in rows)
    return {"rows": rows, "passed": passed, "total": len(rows), "gate": passed == len(rows)}


if __name__ == "__main__":
    r = run()
    for row in r["rows"]:
        print(f"{'ok  ' if row['ok'] else 'FAIL'} {row['kind']:10} {row['id']:32} want {row['want']:8} got {row['got']}")
    print(f"{r['passed']}/{r['total']}")
    sys.exit(0 if r["gate"] else 1)
