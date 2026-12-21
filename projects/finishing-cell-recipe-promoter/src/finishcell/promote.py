from __future__ import annotations

from collections import defaultdict
from statistics import median

from .data import PLATFORM, RUNS
from .tuning import delta, verdict

TOL = 0.15


def evaluated_runs() -> list[dict]:
    return [{**r, "result": verdict(r["material"], r["recipe"], r["ra"]), "delta": delta(r["material"], r["recipe"])} for r in RUNS]


def promotion() -> list[dict]:
    by_mat = defaultdict(list)
    for r in evaluated_runs():
        by_mat[r["material"]].append(r)
    out = []
    for mat, runs in by_mat.items():
        passing = [r for r in runs if r["result"]["verdict"] == "pass" and r["delta"]]
        if not passing:
            out.append({"material": mat, "decision": "stay_local", "sites": sorted({r["site"] for r in runs}),
                        "why": "No tuned run both changed the recipe and passed acceptance.", "platform": PLATFORM[mat]})
            continue
        for key in sorted({k for r in passing for k in r["delta"]}):
            hits = [r for r in passing if key in r["delta"]]
            sites = sorted({r["site"] for r in hits})
            vals = [r["recipe"][key] for r in hits]
            m = median(vals)
            agree = all(abs(v - m) <= TOL * m for v in vals)
            if len(sites) >= 2 and agree:
                dec, why = "promote", f"{len(sites)} sites passed with {key} within {int(TOL * 100)}% of {m:g}."
            elif len(sites) >= 2:
                dec, why = "diverge", f"{len(sites)} sites passed but {key} values {sorted(vals)} disagree; keep per-site until a cause is found."
            else:
                dec, why = "stay_local", f"Only {sites[0]} has a passing run; one site is not a platform capability yet."
            out.append({"material": mat, "param": key, "decision": dec, "sites": sites, "values": sorted(vals), "median": m,
                        "platform_today": PLATFORM[mat][key], "why": why})
    return out
