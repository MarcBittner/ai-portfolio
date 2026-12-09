"""Offline eval on hand-labelled cases: a regression guard, not a benchmark. Labels are hand-written, not generated."""
from __future__ import annotations

import json
from typing import Any

from .data import RECORDS, SECRET, STALE_SECRET
from .diagnose import diagnose
from .ehr import map_visit
from .signing import sign

_n = [0]


def row(eid: int, typ: str, rid: str, attempt: int, at: int, http: int, effect: int, secret: str = SECRET,
        body: str | None = None) -> dict[str, Any]:
    body = body or json.dumps({"id": f"evt_{eid:03d}", "type": typ})
    return {"event_id": f"evt_{eid:03d}", "seq": eid, "type": typ, "appointment_id": rid, "attempt": attempt, "at": at,
            "http_status": http, "latency_ms": 100, "sig_ok": int(http != 401), "effect": effect,
            "signature": sign(secret, at, body), "body": body}


C, P, D = "visit.cancelled", "visit.rescheduled", "visit.scheduled"
LOGS: list[tuple[str, list[dict[str, Any]], set[str]]] = [
    ("all delivered first time", [row(1, D, "r1", 1, 10, 200, 1), row(2, C, "r1", 1, 90, 200, 1)], set()),
    ("secret rotated, receiver stale",
     [row(1, D, "r1", a, t, 401, 0) for a, t in [(1, 10), (2, 70), (3, 370), (4, 2170)]]
     + [row(2, C, "r1", a, t, 401, 0) for a, t in [(1, 90), (2, 150), (3, 450), (4, 2250)]],
     {"stale_secret", "dead_letter"}),
    ("503 then 200, idempotent",
     [row(1, D, "r1", 1, 10, 503, 0), row(1, D, "r1", 2, 70, 200, 1)], {"transient_retry"}),
    ("timeout applied, retry applied again",
     [row(2, C, "r1", 1, 90, 0, 1), row(2, C, "r1", 2, 150, 200, 1)], {"duplicate_side_effect"}),
    ("timeout applied, retry ignored (idempotent)",
     [row(2, C, "r1", 1, 90, 0, 1), row(2, C, "r1", 2, 150, 200, 0)], {"transient_retry"}),
    ("old event arrives last and overwrites",
     [row(3, C, "r1", 1, 90, 200, 1), row(2, P, "r1", 1, 15, 503, 0), row(2, P, "r1", 2, 75, 503, 0),
      row(2, P, "r1", 3, 375, 200, 1)], {"out_of_order"}),
    ("old event arrives last but receiver ignores it",
     [row(3, C, "r1", 1, 90, 200, 1), row(2, P, "r1", 1, 15, 503, 0), row(2, P, "r1", 2, 75, 503, 0),
      row(2, P, "r1", 3, 375, 200, 0)], {"transient_retry"}),
    ("endpoint down, plain 500s",
     [row(1, D, "r1", a, t, 500, 0) for a, t in [(1, 10), (2, 70), (3, 370), (4, 2170)]], {"dead_letter"}),
    ("body altered by a proxy", [row(1, D, "r1", 1, 10, 401, 0, body='{"a":1}') | {"body": '{"a": 1}'}],
     {"signature_mismatch"}),
    ("same event delivered twice after a lost 200",
     [row(1, D, "r1", 1, 10, 200, 1), row(1, D, "r1", 2, 70, 200, 1)], {"duplicate_side_effect"}),
    ("rotated secret signed by sender with the old one",
     [row(1, D, "r1", 1, 10, 401, 0, secret=STALE_SECRET)], {"signature_mismatch"}),
    ("empty log", [], set()),
]
RECORD_CASES = {"ana": set(), "ben": set(), "cho": {"naive_time"}, "dee": {"missing_patient"}, "eli": {"bad_npi"},
                "fay": {"unknown_visit_type"}, "gia": {"naive_time"}, "hal": {"naive_time"}}


def run() -> dict[str, Any]:
    tp: dict[str, int] = {}
    fp: dict[str, int] = {}
    fn: dict[str, int] = {}
    wrong: list[dict[str, Any]] = []
    exact = 0
    for name, rows, want in LOGS:
        got = {f["code"] for f in diagnose(rows)["findings"]}
        exact += got == want
        if got != want:
            wrong.append({"case": name, "expected": sorted(want), "got": sorted(got)})
        for c in got | want:
            bucket = tp if c in got and c in want else fp if c in got else fn
            bucket[c] = bucket.get(c, 0) + 1
    classes = {}
    for c in sorted(set(tp) | set(fp) | set(fn)):
        p = tp.get(c, 0) / max(1, tp.get(c, 0) + fp.get(c, 0))
        r = tp.get(c, 0) / max(1, tp.get(c, 0) + fn.get(c, 0))
        classes[c] = {"precision": round(p, 2), "recall": round(r, 2), "cases": tp.get(c, 0) + fn.get(c, 0)}
    wexact = 0
    for key, want in RECORD_CASES.items():
        got = {i["code"] for i in map_visit(RECORDS[key])["issues"]}
        wexact += got == want
        if got != want:
            wrong.append({"case": f"record {key}", "expected": sorted(want), "got": sorted(got)})
    return {"diagnosis": {"cases": len(LOGS), "exact": exact, "classes": classes},
            "mapping": {"cases": len(RECORD_CASES), "exact": wexact}, "wrong": wrong,
            "gate": {"rule": "every hand-labelled case matches exactly", "pass": not wrong}}


if __name__ == "__main__":
    res = run()
    print(json.dumps(res, indent=2))
    raise SystemExit(0 if res["gate"]["pass"] else 1)
