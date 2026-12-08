"""Offline eval: model-free invariants of the planning arithmetic and the citation checker on corrupted drafts.

    python -m scaledesk.evaluate [--write]   exits 1 when the regression gate fails
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import capacity as cap
from . import data as d
from . import headcount as hc
from . import llm
from . import uptime as up
from . import vendors as vd


def corrupted(fs: list[dict]) -> list[tuple[str, str]]:
    good = hc.template(8)
    return [
        ("invented number", "The first limit is reached in 99 months [F1]."),
        ("unknown fact id", "Hire a database administrator [F9]."),
        ("no citation", "We should hire a database administrator now."),
        ("number from another fact", "The plan needs 55 percent of capacity [F1]."),
        ("empty", ""),
        ("too long", "Fix the earliest limit [F1]. " * 40),
        ("one uncited sentence", good + " This is obviously right."),
        ("cites a fact but changes its number", "Demand is 12 engineer-weeks [F3]."),
    ]


def invariants() -> list[dict]:
    steady, surge = cap.rows(d.SCENARIOS["steady"]), cap.rows(d.SCENARIOS["surge"])
    late_s = sum(r["status"] == "late" for r in surge)
    late_t = sum(r["status"] == "late" for r in steady)
    sv = {s["service"]: s for s in up.services()}
    overlap = up._merge([(0, 60, 1.0), (30, 90, 0.3)])
    return [
        {"name": "faster growth never reaches a limit later", "ok": all(a["months"] >= b["months"] for a, b in zip(sorted(steady, key=lambda r: r["id"]), sorted(surge, key=lambda r: r["id"]), strict=True))},
        {"name": "faster growth never leaves fewer limits late", "ok": late_s >= late_t},
        {"name": "zero growth never saturates", "ok": all(r["months"] is None and r["status"] == "safe" for r in cap.rows(0))},
        {"name": "a limit with a higher elasticity is reached sooner at equal headroom", "ok": cap.months_to_limit(100, 200, 8, 1.2) < cap.months_to_limit(100, 200, 8, 0.7)},
        {"name": "overlapping incident windows are merged, the worse impact counting once", "ok": abs(overlap - 69.0) < 1e-9},
        {"name": "uptime is never above 100 and a breached service is below its target", "ok": all(s["uptime_pct"] <= 100 and (s["status"] != "breached" or s["uptime_pct"] < s["slo"]) for s in sv.values())},
        {"name": "vendor levers never exceed the projected bill", "ok": all(v["lever_usd"] < v["later"] for v in vd.project(d.SCENARIOS["surge"])["vendors"])},
        {"name": "levers always improve gross margin", "ok": all(vd.project(g)["gm_after_levers"] > vd.project(g)["gm_later"] for g in d.SCENARIOS.values())},
        {"name": "more growth never lowers six-month demand", "ok": hc.plan(d.SCENARIOS["surge"])["demand"] >= hc.plan(d.SCENARIOS["steady"])["demand"]},
        {"name": "a database-heavy surge plan triggers a database administrator hire", "ok": any(h["role"] == "Database administrator" for h in hc.plan(d.SCENARIOS["surge"])["hires"])},
        {"name": "every incident has its own facts and a template that passes the checker", "ok": all(not llm.check_cited(up.template(i["id"]), up.facts(i["id"])) for i in d.INCIDENTS)},
        {"name": "every vendor brief template passes the checker", "ok": all(not llm.check_cited(vd.template(g, v["id"]), vd.facts(g, v["id"])) for g in d.SCENARIOS.values() for v in d.VENDORS)},
        {"name": "the plan template passes the checker in every scenario", "ok": all(not llm.check_cited(hc.template(g), hc.facts(g)) for g in d.SCENARIOS.values())},
        {"name": "the downtime sum is order-independent", "ok": up._merge([(0, 10, .5), (5, 20, 1.0), (30, 40, .2)]) == up._merge([(30, 40, .2), (5, 20, 1.0), (0, 10, .5)])},
    ]


def run() -> dict:
    inv = invariants()
    fs = hc.facts(8)
    checker = [{"name": n, "rejected": bool(llm.check_cited(t, fs))} for n, t in corrupted(fs)]
    checker.append({"name": "the deterministic template passes its own checker", "rejected": not llm.check_cited(hc.template(8), fs)})
    ok = all(i["ok"] for i in inv) and all(c["rejected"] for c in checker)
    return {"invariants": inv, "checker": checker, "gate": "PASS" if ok else "FAIL", "offline": True}


def report(r: dict) -> str:
    out = ["# Eval report", "", "Offline and deterministic: no model is called. Regenerate with `python -m scaledesk.evaluate --write`.", "",
           f"Gate: **{r['gate']}**", "", "## Planning invariants", ""]
    out += [f"- {'ok' if i['ok'] else 'FAIL'}: {i['name']}" for i in r["invariants"]]
    out += ["", "## Citation checker (rejects every corrupted draft, accepts the template)", ""]
    out += [f"- {'ok' if c['rejected'] else 'FAIL'}: {c['name']}" for c in r["checker"]]
    return "\n".join(out) + "\n"


def main() -> int:
    r = run()
    text = report(r)
    print(text)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    return 0 if r["gate"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
