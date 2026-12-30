"""Requirements, requirement-based test cases, the simulated lab bench and MC/DC analysis. All invented."""

import csv
import io
from itertools import product

from . import nav

REQUIREMENTS = {
    "LNAV-101": "The software shall compute leg distance within 0.1 NM.",
    "LNAV-102": "The software shall compute the initial true course within 0.1 degrees.",
    "LNAV-103": "The software shall compute turn angle as the shortest signed angle, -180 to +180 degrees.",
    "LNAV-104": "The software shall compute turn radius from ground speed and bank angle, limiting bank to 25 degrees.",
    "LNAV-105": "For a fly-by waypoint the software shall start the turn R tan(turn / 2) before it.",
    "LNAV-106": "The software shall sequence a waypoint when abeam it, or for fly-by when inside the turn distance.",
    "LNAV-107": "The software shall not sequence a fly-over waypoint before it is abeam.",
    "LNAV-108": "The software shall not sequence on a position older than 1.0 second.",
}

# Expected values are worked by hand from the sphere radius and the formulas, not produced by nav.py.
GEOMETRY = [
    ("TC-01", "LNAV-101", "normal", "One degree of latitude", lambda b: nav.distance_nm((0, 0), (1, 0)), 60.04, 0.1),
    ("TC-02", "LNAV-102", "normal", "Course due east along the equator", lambda b: nav.course_deg((0, 0), (0, 1)), 90.0, 0.1),
    ("TC-03", "LNAV-103", "normal", "Turn from 090 to 130", lambda b: nav.turn_angle_deg(90, 130, b), 40.0, 0.1),
    ("TC-04", "LNAV-103", "robustness", "Turn from 350 to 010, across north", lambda b: nav.turn_angle_deg(350, 10, b), 20.0, 0.1),
    ("TC-05", "LNAV-103", "robustness", "Turn from 010 to 350, across north", lambda b: nav.turn_angle_deg(10, 350, b), -20.0, 0.1),
    ("TC-06", "LNAV-104", "normal", "Radius at 250 kt, 25 degrees of bank", lambda b: nav.turn_radius_nm(250, 25), 1.953, 0.005),
    ("TC-07", "LNAV-104", "robustness", "Bank command of 40 degrees is limited", lambda b: nav.turn_radius_nm(250, 40), 1.953, 0.005),
    ("TC-08", "LNAV-105", "normal", "90 degree fly-by turn starts one radius early",
     lambda b: nav.anticipation_nm(2.0, nav.turn_angle_deg(360, 90 if b == "1.4" else 450, b)), 2.0, 0.005),
]

# (id, requirement, kind, title, valid, abeam, fly_by, in_turn, expected)
SEQUENCING = [
    ("TC-09", "LNAV-106", "normal", "Fly-by, inside the turn distance", True, False, True, True, True),
    ("TC-10", "LNAV-106", "normal", "Fly-by, not yet inside the turn distance", True, False, True, False, False),
    ("TC-11", "LNAV-106", "normal", "Abeam the waypoint", True, True, True, False, True),
    ("TC-12", "LNAV-108", "robustness", "Stale position while inside the turn distance", False, False, True, True, False),
]
ADDED = ("TC-13", "LNAV-107", "robustness", "Fly-over, inside the turn distance", True, False, False, True, False)
CONDITIONS = ["position is fresh", "abeam the waypoint", "waypoint is fly-by", "inside turn distance"]


def bench_input(commanded: tuple, stale: bool) -> tuple:
    """What the lab rig actually delivers. A frozen position source repeats an old, not-fresh, far-away position."""
    if not stale:
        return commanded
    return (False, False, commanded[2], False)


def run_tests(build: str = "1.4", bench: str = "clean", added: bool = False) -> dict:
    results = []
    for tid, req, kind, title, fn, expected, tol in GEOMETRY:
        got = fn(build)
        ok = abs(got - expected) <= tol
        results.append({"id": tid, "req": req, "kind": kind, "title": title, "expected": expected, "got": round(got, 3),
                        "result": "PASS" if ok else "FAIL", "cause": "" if ok else "Software: inputs reached the code as commanded"})
    for tid, req, kind, title, *cond, expected in SEQUENCING + ([ADDED] if added else []):
        commanded = tuple(cond)
        delivered = bench_input(commanded, bench == "stale")
        got = nav.sequence_decision(*delivered)
        ok = got == expected
        cause = ""
        if delivered != commanded:
            # A pass on wrong inputs proves nothing either.
            result = "BENCH"
            cause = "Lab bench: position source frozen, inputs differ from the test case. Rerun; not a code fault."
        else:
            result = "PASS" if ok else "FAIL"
            cause = "" if ok else "Software: inputs reached the code as commanded"
        results.append({"id": tid, "req": req, "kind": kind, "title": title, "expected": "sequence" if expected else "hold",
                        "got": "sequence" if got else "hold", "result": result, "cause": cause})
    trace = []
    for rid, text in REQUIREMENTS.items():
        mine = [r for r in results if r["req"] == rid]
        if not mine:
            status = "NO TEST"
        elif any(r["result"] == "FAIL" for r in mine):
            status = "FAILED"
        elif any(r["result"] == "BENCH" for r in mine):
            status = "NOT PROVEN"
        else:
            status = "VERIFIED"
        trace.append({"req": rid, "text": text, "tests": [r["id"] for r in mine], "status": status})
    count = {k: sum(r["result"] == k for r in results) for k in ("PASS", "FAIL", "BENCH")}
    return {"build": nav.BUILDS[build], "bench": bench, "results": results, "trace": trace, "count": count,
            "verified": sum(t["status"] == "VERIFIED" for t in trace), "requirements": len(trace)}


def mcdc(added: bool = False) -> dict:
    cases = {tuple(c): tid for tid, _, _, _, *c, _ in SEQUENCING + ([ADDED] if added else [])}

    def pairs(i):
        for v in product((True, False), repeat=4):
            w = v[:i] + (not v[i],) + v[i + 1:]
            if v[i] and nav.sequence_decision(*v) != nav.sequence_decision(*w):
                yield v, w

    rows, suggestion = [], None
    for i, name in enumerate(CONDITIONS):
        hit = next(((cases[v], cases[w]) for v, w in pairs(i) if v in cases and w in cases), None)
        rows.append({"condition": name, "covered": bool(hit), "pair": list(hit) if hit else []})
        if not hit and suggestion is None:
            need = next((w if v in cases else v for v, w in pairs(i) if (v in cases) != (w in cases)), None)
            if need:
                suggestion = {"condition": name, "inputs": dict(zip(CONDITIONS, need, strict=True)),
                              "expected": "sequence" if nav.sequence_decision(*need) else "hold"}
    done = sum(r["covered"] for r in rows)
    return {"decision": "fresh AND (abeam OR (fly-by AND inside turn distance))", "conditions": rows,
            "covered": done, "total": len(rows), "suggestion": suggestion}


def to_csv(run: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["requirement", "text", "status", "test", "result", "expected", "got", "cause", "build", "bench"])
    by_id = {r["id"]: r for r in run["results"]}
    for t in run["trace"]:
        for tid in t["tests"] or [""]:
            r = by_id.get(tid, {})
            w.writerow([t["req"], t["text"], t["status"], tid, r.get("result", ""), r.get("expected", ""), r.get("got", ""),
                        r.get("cause", ""), run["build"], run["bench"]])
    return out.getvalue()
