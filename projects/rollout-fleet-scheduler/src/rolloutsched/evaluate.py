"""Known-answer checks over the simulator and the judge. `python -m rolloutsched.evaluate` prints the table and exits non-zero on a regression."""

from __future__ import annotations

import sys

from . import plan, sim


def _r(pid: str, wl: str, pr: str) -> dict:
    return plan.run(pid, wl, pr)


def checks() -> list[dict]:
    out = []

    def add(name: str, ok: bool, detail: str) -> None:
        out.append({"check": name, "pass": bool(ok), "detail": detail})

    n = sum(len(sim.durations(w, 7)) for w in sim.WORKLOADS)
    add("every rollout is accounted for", all(_r(p.id, w, pr)["done"] + _r(p.id, w, pr)["failed"] == sim.WORKLOADS[w]["n"] for p in sim.POLICIES for w in sim.WORKLOADS for pr in sim.PREEMPTION), f"{n} rollouts x {len(sim.POLICIES)} policies x 2 pressures")
    add("runs are deterministic", sim.simulate(sim.POLICIES[3], "rl-longtail", "storm") == sim.simulate(sim.POLICIES[3], "rl-longtail", "storm"), "same seed, same result")
    add("on-demand never loses a rollout", all(_r(p.id, w, pr)["preemptions"] == 0 for p in sim.POLICIES if not p.spot for w in sim.WORKLOADS for pr in sim.PREEMPTION), "0 preemptions")
    a, b = _r("auto-spot", "rl-longtail", "storm"), _r("auto-spot-ckpt", "rl-longtail", "storm")
    add("checkpoint resume cuts lost GPU time under a preemption storm", b["lost_gpu_s"] < a["lost_gpu_s"] / 2, f"{a['lost_gpu_s']} -> {b['lost_gpu_s']} GPU-s")
    add("restart-only loses rollouts under a storm, checkpointing does not", a["failed"] > 0 and b["failed"] == 0, f"{a['failed']} vs {b['failed']} failed")
    c, d = _r("fixed-spot", "rl-longtail", "calm"), _r("auto-spot", "rl-longtail", "calm")
    add("autoscaling beats a fixed pool on time at similar cost", d["makespan_s"] < c["makespan_s"] * 0.7 and d["cost_usd"] < c["cost_usd"] * 1.1, f"{c['makespan_s']} s -> {d['makespan_s']} s")
    e, f = _r("auto-spot-ckpt", "rl-longtail", "calm"), _r("auto-spot-ckpt-hedge", "rl-longtail", "calm")
    add("hedging shortens a long-tail job", f["makespan_s"] < e["makespan_s"], f"{e['makespan_s']} s -> {f['makespan_s']} s")
    g, h = _r("fixed-spot", "rl-longtail", "calm"), _r("fixed-ondemand", "rl-longtail", "calm")
    add("spot is cheaper than on-demand at equal pool size", g["cost_usd"] < h["cost_usd"] / 2, f"${g['cost_usd']} vs ${h['cost_usd']}")
    for gid, goal in plan.GOALS.items():
        for w in sim.WORKLOADS:
            for pr in sim.PREEMPTION:
                rows = plan.compare(w, pr)
                opt = plan.best(rows, goal)
                good = opt is None or (plan.judge(rows, goal, opt["letter"])["verdict"] == "optimal" and all(plan.judge(rows, goal, r["letter"])["verdict"] != "optimal" for r in rows if r is not opt))
                add(f"judge: {gid} / {w} / {pr}", good, f"optimum {opt['letter'] if opt else 'none feasible'}")
    bad = plan.judge(plan.compare("rl-longtail", "storm"), plan.GOALS["cheap-by-deadline"], "A")
    add("judge rejects an infeasible pick", bad["verdict"] == "infeasible", bad["verdict"])
    add("judge rejects a non-answer", plan.judge(plan.compare("rl-longtail", "storm"), plan.GOALS["cheap-by-deadline"], None)["verdict"] == "unparseable", "unparseable")
    return out


def run() -> dict:
    cs = checks()
    return {"passed": sum(c["pass"] for c in cs), "total": len(cs), "checks": cs}


if __name__ == "__main__":
    rep = run()
    for c in rep["checks"]:
        print(("PASS " if c["pass"] else "FAIL ") + c["check"] + " - " + c["detail"])
    print(f"{rep['passed']}/{rep['total']}")
    sys.exit(0 if rep["passed"] == rep["total"] else 1)
