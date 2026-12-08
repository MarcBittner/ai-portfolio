"""Engagement logic. Everything a customer is told (gaps, estimate, readiness, verdict) is computed here, not by the model."""

from __future__ import annotations

import heapq
import math
import re

import yaml

from . import data

SHARD_OVERHEAD = 25
COLD_START = 40
IDLE_TAIL = 1.1
WAIT_TARGET = 120
CUT_TARGET = 0.40
HOURS = {"capability": 24, "integration": 32, "reporting": 20, "dashboard": 20, "tuning": 16}
FINDING_CAUSES = {"queue_unknown", "tool_missing_on_queue", "env_secret_missing", "artifact_path_mismatch", "timeout_below_p95", "quota_ceiling", "history_stale"}
CANDIDATE_MAX = [8, 12, 16, 24, 32, 48]
SHARDS = [1, 2, 4, 6, 8]


def pct(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


def _jobs(p: dict, run: dict, step_retry: bool) -> list[str]:
    keys = [s["key"] for s in p["steps"]]
    if not run["retry"]:
        return keys
    if step_retry and p["flaky_step"]:
        return keys + [p["flaky_step"]]
    return keys + keys


def simulate(c: dict, queues: dict | None = None, shards: dict | None = None, step_retry: frozenset | set = frozenset()) -> dict:
    """Event-driven replay of the recorded runs: FIFO per queue, a sharded step takes N agents at once."""
    qcfg = {n: {**q, **(queues or {}).get(n, {})} for n, q in c["queues"].items()}
    free = {n: [0.0] * q["agents"] for n, q in qcfg.items()}
    busy = {n: 0.0 for n in qcfg}
    cold_secs = {n: 0.0 for n in qcfg}
    pipes = {p["id"]: p for p in c["pipelines"]}
    steps = {(p["id"], s["key"]): s for p in c["pipelines"] for s in p["steps"]}
    plan = {r["id"]: _jobs(pipes[r["p"]], r, r["p"] in step_retry) for r in c["runs"]}
    wait = dict.fromkeys(plan, 0.0)
    dur = {}
    step_dur: dict[tuple[str, str], list[float]] = {}
    heap = [(r["t0"], i, 0) for i, r in enumerate(c["runs"])]
    heapq.heapify(heap)
    done_at = {}
    while heap:
        ready, i, j = heapq.heappop(heap)
        run = c["runs"][i]
        key = plan[run["id"]][j]
        s = steps[(run["p"], key)]
        qn = s["queue"] if s["queue"] in qcfg else s["queue0"]
        q, f = qcfg[qn], free[qn]
        n = min((shards or {}).get((run["p"], key), 1), len(f)) if s["parallelizable"] else 1
        f.sort()
        start = max(ready, f[n - 1])
        cold = q["mode"] == "autoscale" and f[0] < start - 300
        if cold:
            start += COLD_START
            cold_secs[qn] += COLD_START * n
        d = run["secs"][key] / n + (SHARD_OVERHEAD if n > 1 else 0)
        for k in range(n):
            f[k] = start + d
        busy[qn] += n * d
        wait[run["id"]] += start - ready - (COLD_START if cold else 0)
        step_dur.setdefault((run["p"], key), []).append(d)
        end = start + d
        if j + 1 < len(plan[run["id"]]):
            heapq.heappush(heap, (end, i, j + 1))
        else:
            done_at[run["id"]] = end
    for r in c["runs"]:
        dur[r["id"]] = done_at[r["id"]] - r["t0"]
    window = data.DAYS * data.DAY
    cost = {}
    for n, q in qcfg.items():
        cost[n] = (q["agents"] * q["rate"] * 24 * data.DAYS if q["mode"] == "static"
                   else (busy[n] + cold_secs[n]) / 3600 * q["rate"] * IDLE_TAIL)
    per = {}
    for p in c["pipelines"]:
        ids = [r["id"] for r in c["runs"] if r["p"] == p["id"]]
        per[p["id"]] = {"runs": len(ids), "p50": pct([dur[x] for x in ids], 0.5), "p95": pct([dur[x] for x in ids], 0.95),
                        "wait_p95": pct([wait[x] for x in ids], 0.95)}
    return {"wait": wait, "dur": dur, "per": per, "cost": cost, "cost_total": sum(cost.values()),
            "util": {n: busy[n] / (len(free[n]) * window) if free[n] else 0.0 for n in qcfg}, "step_p95": {k: pct(v, 0.95) for k, v in step_dur.items()},
            "queue_wait_p95": {n: pct([wait[r["id"]] for r in c["runs"]
                                       if any(steps[(r["p"], k)]["queue0"] == n for k in plan[r["id"]])], 0.95) for n in qcfg}}


def _obs(c: dict) -> dict:
    out = {}
    for p in c["pipelines"]:
        rs = [r for r in c["runs"] if r["p"] == p["id"]]
        out[p["id"]] = {"p95": pct([r["obs_dur"] for r in rs], 0.95), "wait_p95": pct([r["obs_wait"] for r in rs], 0.95)}
    return out


def analyze(c: dict, before: dict | None = None) -> list[dict]:
    before = before or simulate(c)
    rs = c["runs"]
    out = []
    for p in c["pipelines"]:
        per = before["per"][p["id"]]
        worst = sorted((r for r in rs if r["p"] == p["id"]), key=lambda r: -r["obs_wait"])[:3]
        src = [f"run {r['id']}: waited {r['obs_wait'] / 60:.1f} min, total {r['obs_dur'] / 60:.1f} min" for r in worst]
        tw = sum(r["obs_wait"] for r in rs if r["p"] == p["id"]) or 1
        peak = sum(r["obs_wait"] for r in rs if r["p"] == p["id"] and 9 * 3600 <= r["t0"] % data.DAY < 12 * 3600) / tw
        if per["wait_p95"] > 0.2 * per["p95"] and per["wait_p95"] > WAIT_TARGET:
            qs = sorted({s["queue0"] for s in p["steps"]})
            out.append({"type": "queue_starvation", "pipeline": p["id"], "queues": qs, "severity": "high",
                        "text": f"{p['id']}: p95 queue wait {per['wait_p95'] / 60:.1f} min of a {per['p95'] / 60:.1f} min p95 build; "
                                f"queue {', '.join(qs)} averages {max(before['util'][q] for q in qs):.0%} busy over the month but {peak:.0%} of all waiting happens 09:00-12:00",
                        "source": src})
        longest = max((s for s in p["steps"] if s["parallelizable"]), key=lambda s: s["secs"], default=None)
        if longest and longest["secs"] >= 600 and longest["secs"] > 0.4 * sum(s["secs"] for s in p["steps"]):
            out.append({"type": "serial_step", "pipeline": p["id"], "step": longest["key"], "severity": "high",
                        "text": f"{p['id']}: step {longest['key']} runs serially for about {longest['secs'] / 60:.0f} min, "
                                f"{longest['secs'] / sum(s['secs'] for s in p['steps']):.0%} of the pipeline",
                        "source": [f"step {longest['key']}: median {longest['secs']:.0f}s in the recorded runs"]})
        retried = [r for r in rs if r["p"] == p["id"] and r["retry"]]
        if len(retried) / max(1, per["runs"]) >= 0.03 and p["flaky_step"]:
            waste = sum(sum(r["secs"].values()) - r["secs"][p["flaky_step"]] for r in retried)
            out.append({"type": "retry_waste", "pipeline": p["id"], "step": p["flaky_step"], "severity": "medium",
                        "text": f"{p['id']}: {len(retried)} of {per['runs']} runs ({len(retried) / per['runs']:.0%}) were retried as a whole pipeline; "
                                f"{waste / 3600:.0f} agent-hours re-ran steps that had passed",
                        "source": [f"run {r['id']}: retried after {p['flaky_step']}" for r in retried[:3]]})
    for n, q in c["queues"].items():
        if q["mode"] == "static" and before["util"][n] < 0.35:
            out.append({"type": "idle_pool", "queue": n, "severity": "medium",
                        "text": f"queue {n}: {q['agents']} agents paid for around the clock, busy {before['util'][n]:.0%} of the month "
                                f"(${before['cost'][n]:,.0f} a month)",
                        "source": [f"queue {n}: {q['agents']} agents, static, ${q['rate']}/agent-hour"]})
    return out


def _pipeline_yaml(p: dict, c: dict, shards: dict, step_retry: set) -> str:
    steps = []
    for s in p["steps"]:
        st = {"label": s["key"], "command": s["cmd"], "agents": {"queue": s["queue"]}, "timeout_in_minutes": s["timeout_min"]}
        if shards.get((p["id"], s["key"]), 1) > 1:
            st["parallelism"] = shards[(p["id"], s["key"])]
        if s["env"]:
            st["env"] = {e: f"${{{e}}}" for e in s["env"]}
        if s["artifacts"]:
            st["artifact_paths"] = list(s["artifacts"])
        if p["id"] in step_retry and s["key"] == p["flaky_step"]:
            st["retry"] = {"automatic": {"limit": 1}}
        steps.append(st)
    return f"# pipeline: {p['id']}\n" + yaml.safe_dump({"steps": steps}, sort_keys=False)


def _queues_yaml(c: dict, queues: dict) -> str:
    return "# queues\n" + yaml.safe_dump({"queues": {n: {"mode": q.get("mode", "autoscale"), "min_agents": 0, "max_agents": q.get("agents", 0),
                                                       "quota": c["queues"][n]["quota"]} for n, q in queues.items()}}, sort_keys=False)


def _choose(c: dict, before: dict, findings: list[dict]) -> dict:
    """Cheapest configuration of shards and autoscale ceilings that meets the written targets, within the account quotas."""
    shard_steps = {(f["pipeline"], f["step"]) for f in findings if f["type"] == "serial_step"}
    step_retry = {f["pipeline"] for f in findings if f["type"] == "retry_waste"}
    queues = {f_q for f in findings if f["type"] in ("queue_starvation",) for f_q in f["queues"]} | {f["queue"] for f in findings if f["type"] == "idle_pool"}
    targets = {f["pipeline"] for f in findings if f["type"] in ("queue_starvation", "serial_step", "retry_waste")}

    def run(n: int, ceil: int) -> dict:
        qcfg = {q: {"mode": "autoscale", "agents": min(ceil, c["queues"][q]["quota"])} for q in queues}
        return {"queues": qcfg, "shards": dict.fromkeys(shard_steps, n), "step_retry": step_retry,
                "sim": simulate(c, qcfg, dict.fromkeys(shard_steps, n), step_retry)}

    def ok(cfg: dict) -> bool:
        s = cfg["sim"]
        return (all(s["per"][p]["p95"] <= (1 - CUT_TARGET) * before["per"][p]["p95"] for p in targets)
                and all(s["queue_wait_p95"][q] <= WAIT_TARGET for q in queues) and s["cost_total"] <= before["cost_total"] * c["budget_pct"] / 100)

    best = None
    for n in [x for x in SHARDS if x > 1] if shard_steps else [1]:
        for ceil in CANDIDATE_MAX:
            cfg = run(n, ceil)
            if ok(cfg) and (best is None or cfg["sim"]["cost_total"] < best["sim"]["cost_total"]):
                best = cfg
    if best is None:
        n = max(SHARDS) if shard_steps else 1  # no config meets the targets: show the strongest one, criteria will say unmet
        best = run(n, max(CANDIDATE_MAX))
    best["targets"], best["touched"] = sorted(targets), sorted(queues)
    return best


def _timeout_for(c: dict, sim: dict, p: dict, s: dict) -> float:
    return sim["step_p95"][(p["id"], s["key"])] / 60


def _first(c: dict, unknown: dict) -> str:
    pid, label = next(iter(unknown.values()))[0].split("/")
    step = next(s for p in c["pipelines"] if p["id"] == pid for s in p["steps"] if s["key"] == label)
    return f"{label}:{step['queue0']}"


def validate(c: dict, artifacts: list[dict], cfg: dict, before: dict) -> dict:
    checks, causes = [], []

    def add(name, ok, detail, cause=None, fix=None, resources=(), evidence=()):
        checks.append({"name": name, "ok": ok, "detail": detail})
        if not ok and cause:
            causes.append({"cause": cause, "fix_id": fix, "resources": list(resources), "evidence": list(evidence)})

    docs, parse_err = {}, None
    try:
        for a in artifacts:
            docs[a["name"]] = list(yaml.safe_load_all(a["text"]))[0]
    except yaml.YAMLError as exc:
        parse_err = str(exc).splitlines()[0]
    add("every file parses as YAML", parse_err is None, parse_err or f"{len(artifacts)} files read back")
    if parse_err:
        return {"checks": checks, "causes": causes, "replay": {"runs": 0, "ok": 0}}
    qyml = docs["queues.yml"]["queues"]
    steps = [(n[:-4], st) for n, d in docs.items() if n.endswith(".yml") and n != "queues.yml" for st in d["steps"]]
    shape = [st["label"] for _, st in steps if not (st.get("command") and st.get("agents", {}).get("queue"))]
    add("every step has a command and a queue", not shape, ", ".join(shape) or f"{len(steps)} steps")
    unknown = {}
    for pid, st in steps:
        if st["agents"]["queue"] not in c["queues"]:
            unknown.setdefault(st["agents"]["queue"], []).append(f"{pid}/{st['label']}")
    add("every queue exists in the inventory", not unknown, "; ".join(f"{q}: {', '.join(v)}" for q, v in unknown.items()) or "all queues found",
        "queue_unknown", f"retarget:{_first(c, unknown)}" if unknown else None,
        [x for v in unknown.values() for x in v], [f"{x}: queue {q} is not in the inventory" for q, v in unknown.items() for x in v])
    known = [(pid, st) for pid, st in steps if st["agents"]["queue"] in c["queues"]]
    miss_tool, miss_env, miss_art, low_to = {}, {}, [], []
    for pid, st in known:
        q = c["queues"][st["agents"]["queue"]]
        step = next(s for p in c["pipelines"] if p["id"] == pid for s in p["steps"] if s["key"] == st["label"])
        for t in step["tools"]:
            if t not in q["tools"]:
                miss_tool.setdefault((st["agents"]["queue"], t), []).append(f"{pid}/{st['label']}")
        for e in st.get("env", {}):
            if e not in q["env"]:
                miss_env.setdefault((st["agents"]["queue"], e), []).append(f"{pid}/{st['label']}")
        if set(step["produces"]) - set(st.get("artifact_paths", [])):
            miss_art.append((pid, st["label"], sorted(set(step["produces"]) - set(st.get("artifact_paths", [])))))
        p95 = _timeout_for(c, cfg["sim"], next(p for p in c["pipelines"] if p["id"] == pid), step)
        if st["timeout_in_minutes"] < p95 * 1.25:
            low_to.append((pid, st["label"], st["timeout_in_minutes"], p95))
    add("tools each step ran with are on its queue", not miss_tool,
        "; ".join(f"{q}: {t} missing for {', '.join(v)}" for (q, t), v in miss_tool.items()) or "all tools present",
        "tool_missing_on_queue", None, [x for v in miss_tool.values() for x in v],
        [f"{x}: `{t}: command not found` (queue {q} has tools {', '.join(c['queues'][q]['tools'])})" for (q, t), v in miss_tool.items() for x in v])
    if causes and causes[-1]["cause"] == "tool_missing_on_queue":
        q, t = next(iter(miss_tool))
        causes[-1]["fix_id"] = f"tool:{q}:{t}"
    add("secrets each step read are exposed on its queue", not miss_env,
        "; ".join(f"{q}: {e} not exposed for {', '.join(v)}" for (q, e), v in miss_env.items()) or "all variables exposed",
        "env_secret_missing", None, [x for v in miss_env.values() for x in v],
        [f"{x}: {e} is empty on queue {q}" for (q, e), v in miss_env.items() for x in v])
    if causes and causes[-1]["cause"] == "env_secret_missing":
        q, e = next(iter(miss_env))
        causes[-1]["fix_id"] = f"env:{q}:{e}"
    add("artifacts the old jobs published are still collected", not miss_art, "; ".join(f"{p}/{s}: {', '.join(g)}" for p, s, g in miss_art) or "all collected",
        "artifact_path_mismatch", f"artifact:{miss_art[0][1]}" if miss_art else None, [f"{p}/{s}" for p, s, _ in miss_art],
        [f"{p}/{s}: recorded job published {', '.join(g)}, new step collects nothing" for p, s, g in miss_art])
    add("step timeouts cover the replayed p95", not low_to, "; ".join(f"{p}/{s}: {t} min < p95 {x:.1f} min x 1.25" for p, s, t, x in low_to) or "all above p95 + 25%",
        "timeout_below_p95", f"timeout:{low_to[0][1]}:{math.ceil(low_to[0][3] * 1.5)}" if low_to else None, [f"{p}/{s}" for p, s, _, _ in low_to],
        [f"{p}/{s}: timeout {t} min, replayed p95 {x:.1f} min" for p, s, t, x in low_to])
    over = [(q, cfg["queues"][q]["agents"], c["queues"][q]["quota"]) for q in cfg["queues"] if q in qyml and qyml[q]["max_agents"] > c["queues"][q]["quota"]]
    add("queue ceilings are within the account quota", not over, "; ".join(f"{q}: {a} > quota {k}" for q, a, k in over) or "within quota")
    obs = _obs(c)
    stale = [p for p in obs if abs(before["per"][p]["p95"] - obs[p]["p95"]) > 0.05 * max(obs[p]["p95"], 1)]
    add("replay reproduces the recorded p95 within 5%", not stale, "; ".join(f"{p}: replay {before['per'][p]['p95'] / 60:.1f} min vs recorded {obs[p]['p95'] / 60:.1f} min" for p in stale)
        or "replay matches the recorded history", "history_stale", "history:refresh" if stale else None, stale,
        [f"{p}: replayed p95 {before['per'][p]['p95'] / 60:.1f} min, recorded {obs[p]['p95'] / 60:.1f} min; the inventory changed after the export" for p in stale])
    failing = {x for cz in causes for x in cz["resources"]}
    ok_runs = sum(1 for r in c["runs"] if not any(f"{r['p']}/{k}" in failing for k in r["secs"]))
    add("recorded jobs replay on the new setup", ok_runs == len(c["runs"]), f"{ok_runs} of {len(c['runs'])} recorded runs complete" + ("" if ok_runs == len(c["runs"]) else "; the rest hit a failed check above"))
    for cz in causes:
        cz["severity"] = "high"
    return {"checks": checks, "causes": causes, "replay": {"runs": len(c["runs"]), "ok": ok_runs}}


def _risks(c: dict, findings: list[dict], cfg: dict, before: dict) -> list[dict]:
    r = []
    for q in cfg["queues"]:
        k = c["queues"][q]
        if cfg["queues"][q]["agents"] >= k["quota"]:
            r.append({"severity": "high", "text": f"queue {q} needs its whole account quota ({k['quota']}); there is no headroom for a second burst",
                      "source": f"inventory: queue {q} quota {k['quota']}"})
    for f in findings:
        if f["type"] == "retry_waste":
            r.append({"severity": "medium", "text": f"flaky step {f['step']} in {f['pipeline']} is retried, not fixed; the retry hides it", "source": f["source"][0]})
    if c["source_ci"] == "legacy":
        r.append({"severity": "medium", "text": "pipelines come from a legacy server: tools, secrets and artifact paths the old agents had must be re-checked per step",
                  "source": "inventory: source CI is legacy"})
    if any(q["mode"] == "autoscale" for q in cfg["queues"].values()):
        r.append({"severity": "low", "text": f"autoscaled agents pay a cold start of about {COLD_START}s when the queue has been idle", "source": "replay model constant COLD_START"})
    return r


def hours(c: dict, findings: list[dict], cfg: dict) -> dict:
    n = len(cfg["targets"])
    h = 24 + 12 * n + 8 * len(cfg["touched"]) + (16 if c["source_ci"] == "legacy" else 0)
    return {"hours": h, "weeks": max(1, math.ceil(h / 30)), "basis": f"24 base + 12 per pipeline ({n}) + 8 per queue ({len(cfg['touched'])})" + (" + 16 for translating legacy config" if c["source_ci"] == "legacy" else "")}


def full(c: dict) -> dict:
    before = simulate(c)
    findings = analyze(c, before)
    if not findings:
        return {"customer": c["id"], "findings": [], "criteria": [], "status": "none", "artifacts": [], "validation": None, "estimate": None,
                "diagnosis": [], "risks": [], "effort": None, "asks": classify_all(c, []), "decision": decide(c, [], [], [], None),
                "before": _brief(before)}
    cfg = _choose(c, before, findings)
    after = cfg["sim"]
    artifacts = [{"name": f"{p['id']}.yml", "text": _pipeline_yaml(p, c, cfg["shards"], cfg["step_retry"])} for p in c["pipelines"] if p["id"] in cfg["targets"]]
    artifacts.append({"name": "queues.yml", "text": _queues_yaml(c, cfg["queues"])})
    val = validate(c, artifacts, cfg, before)
    est = {"pipelines": [{"id": p, "before_p50": before["per"][p]["p50"], "after_p50": after["per"][p]["p50"], "before_p95": before["per"][p]["p95"],
                          "after_p95": after["per"][p]["p95"], "before_wait": before["per"][p]["wait_p95"], "after_wait": after["per"][p]["wait_p95"]}
                         for p in cfg["targets"]],
           "cost_before": before["cost_total"], "cost_after": after["cost_total"], "shards": {f"{p}/{s}": n for (p, s), n in cfg["shards"].items()},
           "ceilings": {q: v["agents"] for q, v in cfg["queues"].items()}}
    criteria = _criteria(c, est, val, cfg)
    diagnosis = val["causes"] + _quota_causes(c, before, findings, cfg, criteria)
    ready = all(k["met"] for k in criteria) and not diagnosis
    out = {"customer": c["id"], "findings": findings, "artifacts": artifacts, "validation": val, "estimate": est, "criteria": criteria,
           "status": "ready" if ready else "blocked", "risks": _risks(c, findings, cfg, before), "effort": hours(c, findings, cfg),
           "diagnosis": diagnosis, "before": _brief(before)}
    out["asks"] = classify_all(c, findings)
    out["decision"] = decide(c, findings, criteria, diagnosis, est)
    return out


def _quota_causes(c: dict, before: dict, findings: list[dict], cfg: dict, criteria: list[dict]) -> list[dict]:
    short = [k for k in criteria if k["id"] in ("p95", "wait") and not k["met"]]
    pinned = [q for q, v in cfg["queues"].items() if v["agents"] >= c["queues"][q]["quota"]]
    if not short or not pinned:
        return []
    wide = data.get(c["id"])
    wide["queues"] = {n: {**q, "quota": max(CANDIDATE_MAX)} for n, q in c["queues"].items()}
    need = _choose(wide, before, findings)["queues"]
    out = []
    for q in pinned:
        n = need[q]["agents"]
        if n > c["queues"][q]["quota"]:
            out.append({"cause": "quota_ceiling", "fix_id": f"quota:{q}:{n}", "resources": [q], "severity": "high",
                        "evidence": [f"queue {q}: the targets need about {n} agents at the morning peak; the account quota is {c['queues'][q]['quota']}"]})
    return out


def _brief(b: dict) -> dict:
    return {"per": b["per"], "cost": b["cost_total"], "util": b["util"]}


def _criteria(c: dict, est: dict, val: dict, cfg: dict) -> list[dict]:
    cuts = [(1 - p["after_p95"] / p["before_p95"], p["id"]) for p in est["pipelines"]]
    worst = min(cuts)
    waits = [(p["after_wait"], p["id"]) for p in est["pipelines"]]
    wmax = max(waits)
    cap = est["cost_before"] * c["budget_pct"] / 100
    return [
        {"id": "p95", "text": f"p95 build time of the target pipelines down at least {CUT_TARGET:.0%}", "deal_breaker": False, "met": worst[0] >= CUT_TARGET,
         "evidence": f"smallest cut {worst[0]:.0%} ({worst[1]}); " + ", ".join(f"{i} {x:.0%}" for x, i in cuts)},
        {"id": "wait", "text": f"p95 queue wait at most {WAIT_TARGET}s on every touched queue", "deal_breaker": False, "met": wmax[0] <= WAIT_TARGET,
         "evidence": f"highest {wmax[0]:.0f}s ({wmax[1]})"},
        {"id": "cost", "text": f"monthly compute at most {c['budget_pct']}% of today's ${est['cost_before']:,.0f}", "deal_breaker": True, "met": est["cost_after"] <= cap,
         "evidence": f"${est['cost_after']:,.0f} a month after, cap ${cap:,.0f}"},
        {"id": "validator", "text": "the generated files pass the validator on every recorded job", "deal_breaker": False, "met": not val["causes"],
         "evidence": f"{val['replay']['ok']} of {val['replay']['runs']} recorded runs replay; {len(val['causes'])} open cause(s)"}]


def decide(c: dict, findings: list[dict], criteria: list[dict], causes: list[dict], est: dict | None) -> dict:
    if not findings:
        return {"verdict": "decline", "why": "Nothing in the run history is a measurable gap: queue waits are short, no step dominates and the pool already scales. "
                "There is no deliverable that moves a number the customer cares about, so the work asked for belongs elsewhere."}
    broken = [k for k in criteria if not k["met"] and k["id"] != "validator"]
    dealbreak = [k for k in broken if k["deal_breaker"]]
    if dealbreak:
        return {"verdict": "decline", "why": "The deal-breaker criterion cannot be met by any configuration within the quotas: " + "; ".join(k["text"] for k in dealbreak) + "."}
    if causes or broken:
        what = ", ".join(cz["cause"].replace("_", " ") for cz in causes) or ", ".join(k["text"] for k in broken)
        return {"verdict": "proceed_after_fix", "why": f"The engagement is worth doing, but the deliverable is not ready: {what}. Fix first, then re-run."}
    return {"verdict": "proceed", "why": "Every criterion is met on the replay and the generated files pass the validator."}


SERIAL_RX = r"shard|parallel|tests?\b.{0,20}(faster|time|wall|slow)|faster tests?|speed up .*tests?"
KEYWORDS = [
    (r"train|workshop|teach|onboard", "training", ""),
    (r"migrat|convert .*(jobs|pipelines)|port .*jobs|\d+ jobs", "migration", ""),
    (r"hourly|on-?call|staff aug|embedded contractor", "hourly", ""),
    (r"flaky|quarantine", "tuning", "flaky-quarantine"),
    (r"cost.*(team|report)|chargeback|spend per", "reporting", "cost-attribution"),
    (r"dashboard|slides|executive", "dashboard", ""),
    (SERIAL_RX, "tuning", ""),
    (r"queue|wait|autoscal|pool", "tuning", ""),
    (r"arm64?|gpu|windows|macos", "capability", ""),
]


def kind_of(text: str) -> tuple[str, str]:
    for rx, kind, pat in KEYWORDS:
        if re.search(rx, text.lower()):
            return kind, pat
    return "capability", ""


def classify(ask: dict, c: dict, findings: list[dict]) -> dict:
    kind, pat = ask.get("kind"), ask.get("pattern", "")
    seen = [x["name"] for x in data.customers().values() if x["id"] != c["id"] and any(a["pattern"] == pat for a in x["asks"])] if pat else []
    types = {f["type"] for f in findings}
    addresses = ask.get("addresses") or {"tuning": ""}.get(kind, "")
    if kind in ("training", "migration", "hourly"):
        return {"route": "route_out", "reason": f"{kind} is a different engagement type, not a deliverable built into the platform", "hours": 0}
    if kind == "integration" or (addresses and addresses in types):
        return {"route": "in_scope", "reason": "answers a gap found in the run history" if addresses else "is the engagement itself", "hours": 0}
    if pat and seen:
        return {"route": "product_gap", "reason": f"also asked for by {len(seen)} other customer(s): hand to Product as a roadmap item, not a one-off build", "hours": 0, "seen_in": seen}
    return {"route": "change_request", "reason": "not covered by the agreed deliverable and nobody else asked: priced as added scope and signed before work starts",
            "hours": HOURS.get(kind, 24)}


def classify_all(c: dict, findings: list[dict]) -> list[dict]:
    return [{"id": a["id"], "text": a["text"], "kind": a["kind"], **classify(a, c, findings)} for a in c["asks"]]


def classify_text(text: str, c: dict, findings: list[dict]) -> dict:
    kind, pat = kind_of(text)
    ask = {"kind": kind, "pattern": pat, "addresses": ""}
    low = text.lower()
    if re.search(SERIAL_RX, low):
        ask["addresses"] = "serial_step"
    elif re.search(r"queue|wait|autoscal|pool", low):
        ask["addresses"] = "queue_starvation"
    return {"text": text, "kind": kind, **classify(ask, c, findings)}


