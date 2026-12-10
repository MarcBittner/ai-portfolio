"""Offline checks, reported per class. `python -m burstlab.evaluate` exits 1 on any miss."""

from . import ai, lineage, queue

QUEUE_CASES = [
    ("all protections on", {}, {"lost": False, "duplicates": False, "slow": False}),
    ("ack on receipt", {"ack_after_write": False}, {"lost": True}),
    ("no unique key", {"idempotent": False}, {"duplicates": True}),
    ("one shared queue", {"separate_lanes": False}, {"slow": True}),
]
# (user, sample, record ids that must come back)
ACCESS_CASES = [
    ("alpha scientist", "S-100", {"S-100", "A-101", "A-102", "P-110", "R-120", "L-130", "R-140"}),
    ("beta scientist", "S-200", {"S-200", "R-210"}),
    ("alpha scientist", "S-200", set()),
    ("beta scientist", "S-100", set()),
    ("beta scientist", "R-120", set()),
    ("platform auditor", "S-200", {"S-200", "R-210"}),
]
# (model text, should it be shown)
ANSWER_CASES = [
    ("The plate reader gave IC50 = 42 nM and passed QC [R-120].", True),
    ("Coverage was 31x, below 50x, so sequencing failed QC [R-140].", True),
    ("The IC50 was 24 nM [R-120].", False),
    ("HPLC purity was fine [R-210].", False),
    ("Everything looks good.", False),
    ("All results passed [R-120] [R-140].", False),
]


def run() -> dict:
    rows = []
    ok = 0
    for _, change, want in QUEUE_CASES:
        r = queue.run(**change)
        got = {"lost": r["lost"] > 0, "duplicates": r["duplicates"] > 0,
               "slow": r["user_p95_wait_s"] > 5}
        ok += all(got[k] == v for k, v in want.items())
    rows.append({"class": "queue protections", "passed": ok, "total": len(QUEUE_CASES)})
    ok = sum({n["id"] for n in lineage.trace(s, u)} == want for u, s, want in ACCESS_CASES)
    rows.append({"class": "who can read which sample", "passed": ok, "total": len(ACCESS_CASES)})
    records = lineage.trace("S-100", "alpha scientist")
    for label, want in (("good answers shown", True), ("bad answers held back", False)):
        cases = [t for t, w in ANSWER_CASES if w is want]
        ok = sum((not ai.check_answer(t, records)) is want for t in cases)
        rows.append({"class": label, "passed": ok, "total": len(cases)})
    return {"rows": rows, "passed": all(r["passed"] == r["total"] for r in rows)}


if __name__ == "__main__":
    report = run()
    for row in report["rows"]:
        print(f"{row['class']:28} {row['passed']}/{row['total']}")
    raise SystemExit(0 if report["passed"] else 1)
