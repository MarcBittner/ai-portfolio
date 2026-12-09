"""Scores triage on labelled variants (including look-alikes) and the gate on labelled good and bad repairs."""
from __future__ import annotations

from dataclasses import replace

from . import gate
from .jobs import BY_ID, JOBS
from .triage import triage


def triage_cases() -> list[tuple]:
    e, f, r, i, s = (BY_ID[k] for k in ("efficiency", "flaky", "runner", "inherited", "streak"))
    return [
        ("regression", e), ("regression", s), ("regression", BY_ID["export"]),
        # look-alikes: the log mentions a network or timeout problem but the tests ran and fail every time
        ("regression", replace(e, log="warning: connection reset, retrying\nFAILED test_no_time_in_bed\n1 failed, 1 passed")),
        ("regression", replace(s, reruns=())),
        ("flaky", f), ("flaky", replace(f, reruns=(True,))), ("flaky", replace(e, reruns=(False, True))),
        ("infrastructure", r), ("infrastructure", replace(r, log="fatal: Could not resolve host: packages.internal")),
        ("infrastructure", replace(r, log="The runner has lost communication with the server.")),
        ("already_broken", i), ("already_broken", replace(i, reruns=())),
        ("unknown", replace(f, reruns=())), ("unknown", replace(r, log="Process completed with exit code 1")),
    ]


def summary() -> dict:
    rows: dict[str, list[int]] = {}
    for want, job in triage_cases():
        row = rows.setdefault(f"triage: {want.replace('_', ' ')}", [0, 0])
        row[0] += triage(job)["cause"] == want
        row[1] += 1
    for job in JOBS:
        if not job.reference:
            continue
        good = rows.setdefault("gate: accepts a correct repair", [0, 0])
        good[0] += gate.judge(job, job.reference)["ok"]
        good[1] += 1
        for code in job.bad.values():
            bad = rows.setdefault("gate: blocks a bad repair", [0, 0])
            bad[0] += not gate.judge(job, code)["ok"]
            bad[1] += 1
    table = [{"class": k, "correct": v[0], "total": v[1]} for k, v in rows.items()]
    return {"classes": table, "passed": all(r["correct"] == r["total"] for r in table)}
