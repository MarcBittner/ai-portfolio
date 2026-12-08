"""Findings, change proposals and the blast-radius guard. Pure functions over an env."""

from __future__ import annotations

import math
from typing import Any

from . import sim

Env = dict[str, Any]

STALL_MIN = 0.10
COLD_DAYS = 90
SAVINGS_MIN_USD = 100.0
SMALL_FILE_KB = 1024


def fastest_tier(env: Env) -> str:
    return max(env["tiers"], key=lambda t: env["tiers"][t]["read_gbps"])


def coldest_tier(env: Env) -> str:
    return min(env["tiers"], key=lambda t: env["tiers"][t]["usd_tb_month"])


def metrics(env: Env) -> dict[str, Any]:
    thr = sim.throughput(env)
    fc = sim.forecast(env, fastest_tier(env))
    return {"idle_usd_day": thr["idle_usd_day"], "storage_usd_month": sim.storage_usd_month(env),
            "days_to_95": fc["days_to_95"] if fc else None,
            "ckpt_tb": round(sum(sim.ckpt_retained_tb(c) for c in env["checkpoints"]), 3)}


def _check(rule: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"rule": rule, "ok": ok, "detail": detail}


def blast(env: Env, change: str) -> dict[str, Any]:
    kind, a = sim.parse(change)
    pol = env["policy"]
    ds = {d["id"]: d for d in env["datasets"]}
    checks: list[dict[str, Any]] = []
    tb = 0.0
    dest: str | None = None
    jobs: list[str] = []
    hours = 0.0
    if kind in ("promote", "demote", "repack"):
        d = ds[a[0]]
        total = sum(d["placement"].values())
        jobs = [j["id"] for j in env["jobs"] if j["dataset"] == d["id"] and j["demand_gbps"] > 0]
        if kind == "promote":
            dest = a[2]
            on_src = sum(v for t, v in d["placement"].items() if t != dest)
            tb = min(float(a[1]), on_src)
        elif kind == "demote":
            dest, tb = coldest_tier(env), total
        else:
            dest, tb = max(d["placement"], key=lambda t: d["placement"][t]), total
        rate = min(pol["migrate_gbps"], env["tiers"][dest]["write_gbps"])
        hours = round(tb * 1000 / rate / 3600, 1)
        t = env["tiers"][dest]
        util = 100 * (sim.used_tb(env, dest) + tb) / t["capacity_tb"]
        checks.append(_check("change size", tb <= pol["max_move_tb"],
                             f"{tb:g} TB moved or rewritten, limit {pol['max_move_tb']:g} TB per change"))
        checks.append(_check("destination headroom", util <= pol["max_util_pct"],
                             f"{t['label']} would be {util:.1f}% full, limit {pol['max_util_pct']:g}%"
                             + (" (temporary copy space)" if kind == "repack" else "")))
        if kind == "demote":
            checks.append(_check("no active reader", not jobs,
                                 "no job reads it" if not jobs else f"read by {', '.join(jobs)}"))
        if kind == "repack":
            checks.append(_check("job restart", True,
                                 f"{', '.join(jobs) or 'no job'} restarts to read shards"))
    elif kind == "retention":
        cp = next(c for c in env["checkpoints"] if c["id"] == a[0])
        new = {"keep_last": int(a[1]), "keep_every": int(a[2]), "keep_final": True}
        gap = sim.worst_milestone_gap_h(cp, new)
        checks.append(_check("newest checkpoints kept", int(a[1]) >= 3, f"keeps last {a[1]}"))
        checks.append(_check("milestone spacing", gap <= 6.0, f"worst gap between kept checkpoints {gap:g} h"))
        gone = sim.ckpt_count(cp) - len(sim.retained_indices(sim.ckpt_count(cp), new))
        checks.append(_check("deletion is final", True, f"deletes {gone} checkpoints; review the list before apply"))
    elif kind == "expand":
        t = env["tiers"][a[0]]
        usd = float(a[1]) * t["usd_tb_month"]
        checks.append(_check("commitment", True, f"+{float(a[1]):g} TB = +${usd:,.0f}/month once racked"))
        dest = a[0]
    return {"tb_moved": round(tb, 2), "migration_hours": hours, "jobs": jobs, "dest": dest,
            "checks": checks, "blocked": any(not c["ok"] for c in checks)}


def _diff(env: Env, change: str) -> list[str]:
    kind, a = sim.parse(change)
    if kind == "promote":
        d = next(x for x in env["datasets"] if x["id"] == a[0])
        src = [t for t in d["placement"] if t != a[2]]
        return [f"dataset {a[0]}", f"- tier: {', '.join(src)}", f"+ tier: {a[2]}   # {a[1]} TB"]
    if kind == "demote":
        return [f"dataset {a[0]}", "- tier: vast", f"+ tier: {coldest_tier(env)}"]
    if kind == "repack":
        d = next(x for x in env["datasets"] if x["id"] == a[0])
        return [f"dataset {a[0]}", f"- avg_file_kb: {d['avg_file_kb']:g}", "+ avg_file_kb: 1048576   # 1 GB shards"]
    if kind == "retention":
        cp = next(c for c in env["checkpoints"] if c["id"] == a[0])
        old = "keep all" if cp["policy"] is None else str(cp["policy"])
        return [f"checkpoints {a[0]}", f"- retention: {old}",
                f"+ retention: keep_last={a[1]} keep_every={a[2]} keep_final=true"]
    return [f"tier {a[0]}", f"- capacity_tb: {env['tiers'][a[0]]['capacity_tb']:g}",
            f"+ capacity_tb: {env['tiers'][a[0]]['capacity_tb'] + float(a[1]):g}"]


def _fmt_usd(x: float) -> str:
    return f"${x:,.0f}"


def _rationale(env: Env, kind: str, a: list[str], b: dict[str, Any], af: dict[str, Any], extra: dict[str, Any]) -> str:
    if kind == "promote":
        e = extra
        return (f"{a[0]} wants {e['demand']:g} GB/s but {e['tier_label']} serves {e['delivered']:g} GB/s: "
                f"{e['stall'] * 100:.1f}% of the GPUs reading it wait, {_fmt_usd(e['idle'])}/day of idle GPU time. "
                f"Moving {a[1]} TB to the flash tier adds "
                f"{_fmt_usd(af['storage_usd_month'] - b['storage_usd_month'])}/month of storage and cuts "
                f"cluster idle GPU time from {_fmt_usd(b['idle_usd_day'])} to {_fmt_usd(af['idle_usd_day'])}/day.")
    if kind == "repack":
        e = extra
        return (f"{a[0]} is {e['avg_kb']:g} KB files: the tier's metadata rate caps reads at "
                f"{e['cap']:g} GB/s against {e['demand']:g} GB/s wanted ({e['stall'] * 100:.1f}% stall, "
                f"{_fmt_usd(e['idle'])}/day idle GPUs). Packing into 1 GB shards removes the cap and cuts "
                f"cluster idle GPU time from {_fmt_usd(b['idle_usd_day'])} to {_fmt_usd(af['idle_usd_day'])}/day.")
    if kind == "retention":
        e = extra
        return (f"{a[0]} keeps all {e['count']} checkpoints ({e['now_tb']:g} TB). Keep the last {a[1]}, one every "
                f"{a[2]} (worst gap {e['gap']:g} h) and the final: {e['kept']} kept, {e['after_tb']:g} TB, "
                f"saves {_fmt_usd(b['storage_usd_month'] - af['storage_usd_month'])}/month.")
    if kind == "demote":
        e = extra
        return (f"{a[0]} ({e['tb']:g} TB) has not been read for {e['idle']:g} days and no job uses it. "
                f"On cold storage it saves {_fmt_usd(b['storage_usd_month'] - af['storage_usd_month'])}/month; "
                f"a full restore takes about {e['restore_h']:g} h.")
    return (f"{a[0]} grows {extra['daily']:g} TB/day and reaches 95% in {extra['days']:g} days, but new capacity "
            f"takes {env['lead_time_days']} days to arrive. Order {a[1]} TB now, or reclaim cold data first.")


def findings(env: Env) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    thr = sim.throughput(env)
    fast = fastest_tier(env)
    base = metrics(env)
    pol = env["policy"]
    ds_by = {d["id"]: d for d in env["datasets"]}

    def add(kind: str, target: str, title: str, change: str, extra: dict[str, Any], impact: float) -> None:
        after_env = sim.apply_change(env, change)
        af = metrics(after_env)
        ck, a = sim.parse(change)
        bl = blast(env, change)
        rec = {"id": change, "kind": kind, "target": target, "title": title, "diff": _diff(env, change),
               "before": base, "after": af, "blast": bl, "impact_usd_month": round(impact, 2),
               "rationale": _rationale(env, ck, a, base, af, extra), "facts": extra}
        if ck == "promote" and bl["blocked"]:
            on_src = bl["tb_moved"]
            n = sim.waves(on_src, pol["max_move_tb"])
            wave = round(math.ceil(on_src / n * 100) / 100, 2)
            wid = f"promote:{target}:{wave:g}:{a[2]}"
            rec["alternative"] = {"id": wid, "label": f"Move {wave:g} TB now ({n} waves)", "blast": blast(env, wid),
                                  "diff": _diff(env, wid), "before": base,
                                  "after": metrics(sim.apply_change(env, wid)),
                                  "rationale": f"First wave of {wave:g} TB; the rest is proposed again afterwards."}
        out.append(rec)

    for d in env["datasets"]:
        t = thr["datasets"].get(d["id"])
        if not t or t["stall"] < STALL_MIN:
            continue
        j_gpus = sum(j["gpus"] for j in env["jobs"] if j["dataset"] == d["id"])
        idle_day = j_gpus * 24 * env["gpu_hour_usd"] * t["stall"]
        daily = idle_day * 30
        if t["limit"] == "metadata" and d["avg_file_kb"] <= SMALL_FILE_KB:
            tier = env["tiers"][t["limit_tier"]]
            cap = round(tier["meta_ops"] * d["avg_file_kb"] / 1e6, 2)
            out_extra = {"avg_kb": d["avg_file_kb"], "cap": cap, "demand": t["demand"], "stall": t["stall"],
                         "idle": round(idle_day, 2)}
            add("repack_small_files", d["id"], f"Repack {d['id']} into large shards",
                f"repack:{d['id']}", out_extra, daily)
        elif t["limit"] == "bandwidth" and t["limit_tier"] != fast:
            tb = round(sum(v for k, v in d["placement"].items() if k != fast), 2)
            ex = {"demand": t["demand"], "delivered": t["delivered"], "stall": t["stall"],
                  "tier_label": env["tiers"][t["limit_tier"]]["label"], "idle": round(idle_day, 2)}
            add("promote_starved", d["id"], f"Promote {d['id']} to {env['tiers'][fast]['label']}",
                f"promote:{d['id']}:{tb:g}:{fast}", ex, daily)

    cold = coldest_tier(env)
    for d in env["datasets"]:
        total = sum(d["placement"].values())
        if (set(d["placement"]) == {fast} and d["last_access_days"] >= COLD_DAYS
                and not any(j["dataset"] == d["id"] for j in env["jobs"])):
            saved = total * (env["tiers"][fast]["usd_tb_month"] - env["tiers"][cold]["usd_tb_month"])
            ex = {"tb": total, "idle": d["last_access_days"],
                  "restore_h": round(total * 1000 / env["tiers"][cold]["read_gbps"] / 3600, 1)}
            add("demote_cold", d["id"], f"Demote {d['id']} to cold storage", f"demote:{d['id']}", ex, saved)

    for c in env["checkpoints"]:
        opt = sim.optimal_policy(c)
        now_tb = sim.ckpt_retained_tb(c)
        opt_tb = len(sim.retained_indices(sim.ckpt_count(c), opt)) * c["size_tb"]
        saved = (now_tb - opt_tb) * env["tiers"][c["tier"]]["usd_tb_month"]
        if now_tb >= 1.5 * opt_tb and saved >= SAVINGS_MIN_USD:
            ex = {"count": sim.ckpt_count(c), "now_tb": round(now_tb, 2), "after_tb": round(opt_tb, 2),
                  "kept": len(sim.retained_indices(sim.ckpt_count(c), opt)),
                  "gap": sim.worst_milestone_gap_h(c, opt)}
            add("retention", c["id"], f"Prune {c['id']} checkpoints",
                f"retention:{c['id']}:{opt['keep_last']}:{opt['keep_every']}", ex, saved)

    fc = sim.forecast(env, fast)
    if fc and fc["days_to_95"] is not None and fc["days_to_95"] < env["lead_time_days"]:
        need = fc["daily_tb"] * (env["lead_time_days"] + 30) - (fc["limit_tb"] - fc["used_tb"])
        add_tb = max(10, math.ceil(need / 10) * 10)
        price = env["tiers"][fast]["usd_tb_month"]
        add("expand_capacity", fast, f"Order {add_tb} TB for {env['tiers'][fast]['label']}",
            f"expand:{fast}:{add_tb}", {"daily": fc["daily_tb"], "days": fc["days_to_95"]}, -add_tb * price)

    out.sort(key=lambda r: -r["impact_usd_month"])
    return out


def converge(env: Env, limit: int = 12) -> tuple[Env, list[str]]:
    """Apply every non-blocked proposal (or its alternative) until none remain."""
    applied: list[str] = []
    for _ in range(limit):
        step = None
        for f in findings(env):
            cand = f["id"] if not f["blast"]["blocked"] else (f.get("alternative") or {}).get("id")
            if cand and not blast(env, cand)["blocked"]:
                step = cand
                break
        if step is None:
            break
        env = sim.apply_change(env, step)
        applied.append(step)
    return env, applied
