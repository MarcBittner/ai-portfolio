"""The investigation loop. Code decides: it picks the tools, tests each hypothesis with
a stated rule whose thresholds live in the skills, and every claim points at the
notebook cell holding its evidence. The model only narrates and proposes (see narrate.py)."""

from __future__ import annotations

import itertools
import time
from functools import lru_cache

from dbra import planner, skills, tools
from dbra.fleet import BASE_END, HOSTS, SCENARIOS, generate

CAUSE_SKILL = {"missing_index": "missing-index", "replication_lag_batch": "replication-lag",
               "cache_eviction": "cache-eviction", "connection_leak": "connection-leak",
               "config_drift": "config-drift", "false_alarm": "alert-triage"}
ACTION_TEXT = {
    "create_index": "Create index on {table} ({cols}) with CREATE INDEX CONCURRENTLY",
    "throttle_job": "Throttle job {value} to 25% of its write rate",
    "resize_cache_node": "Raise the {value} node size one step (Terraform plan, then apply)",
    "set_connection_limit": "Cap {value} at 20 connections and end its idle-in-transaction "
                            "sessions",
    "terraform_apply": "Re-apply Terraform to restore {param} on {host}",
}
SIGNAL_LABEL = {"p95_ms": "p95 latency", "conns_pct": "connection use", "repl_lag_s":
                "replication lag", "hit_rate": "cache hit rate"}


@lru_cache(maxsize=64)
def fleet_for(scenario: str, seed: int = 0):
    return generate(scenario, seed)


class _Notebook:
    def __init__(self) -> None:
        self.cells: list[dict] = []
        self._n = itertools.count(1)

    def add(self, kind: str, title: str, **kw) -> dict:
        cell = {"id": f"c{next(self._n)}", "kind": kind, "title": title, **kw}
        self.cells.append(cell)
        return cell


def _calls(fl, specs: list[tuple[str, dict]]) -> list[dict]:
    return [{"label": label, "spec": s, "result": tools.run(fl, s)} for label, s in specs]


def _row(call: dict, window: str | None = None) -> dict:
    rows = call["result"]["rows"]
    return next(r for r in rows if r.get("window") == window) if window else rows[0]


def _th(key: str, default: float) -> float:
    return skills.threshold("alert-triage", key, default)


def _test_index(fl, nb, host, slow_call):
    rows = slow_call["result"]["rows"]
    if not rows:
        return None
    top = rows[0]
    fp = top["fingerprint"]
    base = tools.run(fl, {"tool": "slow_queries", "host": host, "window": "baseline"})
    base_n = next((r["n"] for r in base["rows"] if r["fingerprint"] == fp), 0)
    inc_n = top["n"]
    rate_ratio = round((inc_n / 20) / max(base_n / BASE_END, 0.05), 1)
    exp = tools.run(fl, {"tool": "explain", "fingerprint": fp})
    plan = exp["rows"][0]
    ok = (top["share"] >= _th("explain_min", 0.5) and rate_ratio >= _th("rate_ratio_min", 5.0)
          and plan["gain"] >= _th("gain_min", 10.0))
    cell = nb.add(
        "test", f"query-agent: is it query {fp}?", agent="query-agent", cause="missing_index",
        queries=[{"label": "slow queries now", "spec": slow_call["spec"],
                  "result": slow_call["result"]},
                 {"label": "same host, baseline", "spec": {"tool": "slow_queries", "host": host,
                                                           "window": "baseline"}, "result": base},
                 {"label": "query plan analysis", "spec": {"tool": "explain", "fingerprint": fp},
                  "result": exp}],
        finding=(f"{fp} is {int(top['share'] * 100)}% of slow-query time, {rate_ratio}x its "
                 f"baseline rate; the plan is '{plan['plan_now']}' and the best new index "
                 f"({plan['best_new_index']}) is {plan['gain']}x cheaper. "
                 f"{'Supported' if ok else 'Refuted'}."),
        supported=ok, skill="missing-index")
    return ok, cell, {"dimension": "query", "value": fp}


def _test_conns(fl, nb, host):
    if HOSTS[host]["engine"] == "redis" or host not in fl.conn_by_app:
        return None
    call = {"label": "connections by application", "spec": {"tool": "conn_by_app", "host": host}}
    call["result"] = tools.run(fl, call["spec"])
    top = call["result"]["rows"][0]
    peak = max(tools.series(fl, host, "conns_pct")[BASE_END:])
    ok = (peak >= _th("conns_pct_min", 85.0) and top["ratio"] >= _th("conns_ratio_min", 3.0)
          and top["share"] >= _th("conns_share_min", 0.5))
    cell = nb.add(
        "test", f"capacity-agent: is {top['app']} holding the connections?",
        agent="capacity-agent", cause="connection_leak", queries=[call],
        finding=(f"{top['app']} holds {int(top['share'] * 100)}% of connections, {top['ratio']}x "
                 f"its baseline; host peak {round(peak)}% of max_connections. "
                 f"{'Supported' if ok else 'Refuted'}."),
        supported=ok, skill="connection-leak")
    return ok, cell, {"dimension": "app", "value": top["app"]}


def _test_eviction(fl, nb, host):
    if HOSTS[host]["engine"] != "redis":
        return None
    specs = [("memory", {"tool": "metric", "host": host, "name": "mem_pct"}),
             ("evictions", {"tool": "metric", "host": host, "name": "evictions"}),
             ("hit rate", {"tool": "metric", "host": host, "name": "hit_rate"})]
    calls = _calls(fl, specs)
    mem, ev = _row(calls[0], "incident"), _row(calls[1], "incident")
    evb = _row(calls[1], "baseline")
    ratio = round(ev["mean"] / max(evb["mean"], 1.0), 1)
    ok = mem["max"] >= _th("mem_pct_min", 98.0) and ratio >= _th("evictions_ratio_min", 50.0)
    cell = nb.add(
        "test", f"capacity-agent: is {host} out of memory?", agent="capacity-agent",
        cause="cache_eviction", queries=calls,
        finding=(f"Memory peaked at {mem['max']}% and evictions run {ratio}x baseline. "
                 f"{'Supported' if ok else 'Refuted'}."),
        supported=ok, skill="cache-eviction")
    return ok, cell, {"dimension": "host", "value": host}


def _onset(vals: list[float]) -> int:
    base = max(sum(vals[:BASE_END]) / BASE_END, 0.5)
    return next((t for t in range(BASE_END, len(vals)) if vals[t] > 2 * base), BASE_END)


def _test_lag(fl, nb, host):
    meta = HOSTS[host]
    if meta["role"] != "replica":
        return None
    primary = meta["peer"]
    lag = tools.series(fl, host, "repl_lag_s")
    onset = _onset(lag)
    calls = _calls(fl, [("primary write throughput",
                         {"tool": "metric", "host": primary, "name": "write_mb_s"}),
                        ("change events", {"tool": "events"})])
    w = _row(calls[0], "incident")["mean"] / max(_row(calls[0], "baseline")["mean"], 0.1)
    w = round(w, 1)
    job = next((e for e in calls[1]["result"]["rows"] if e["kind"] == "job_start"
                and e["host"] == primary and onset - 5 <= e["ts"] <= onset + 2), None)
    ok = w >= _th("write_ratio_min", 3.0) and job is not None
    cell = nb.add(
        "test", f"change-agent: is a bulk job feeding {host}?", agent="change-agent",
        cause="replication_lag_batch", queries=calls,
        finding=(f"Lag began at minute {onset}; primary writes are {w}x baseline; "
                 + (f"job '{job['detail']}' started at minute {job['ts']}. "
                    if job else "no job started near the onset. ")
                 + f"{'Supported' if ok else 'Refuted'}."),
        supported=ok, skill="replication-lag")
    return ok, cell, {"dimension": "job", "value": job["detail"] if job else None}


def _test_drift(fl, nb, host):
    calls = _calls(fl, [("running parameters vs Terraform", {"tool": "params_diff", "host": host}),
                        ("change events", {"tool": "events"})])
    diff = calls[0]["result"]["rows"]
    manual = [e for e in calls[1]["result"]["rows"] if e["kind"] == "config_change"
              and e["host"] == host]
    ok = bool(diff) and bool(manual)
    d = diff[0] if diff else None
    cell = nb.add(
        "test", f"change-agent: has {host} drifted from Terraform?", agent="change-agent",
        cause="config_drift", queries=calls,
        finding=((f"{d['param']} is {d['actual']} on {host}, Terraform says {d['terraform']}; "
                  f"changed from a {manual[0]['actor']} at minute {manual[0]['ts']}. " if ok else
                  "Running parameters match Terraform on this host. ")
                 + f"{'Supported' if ok else 'Refuted'}."),
        supported=ok, skill="config-drift")
    return ok, cell, {"dimension": "parameter", "value": f"{host}:{d['param']}" if d else None}


def investigate(scenario_id: str, seed: int = 0) -> dict:
    sc = SCENARIOS[scenario_id]
    fl = fleet_for(scenario_id, seed)
    nb = _Notebook()
    host, signal = sc.alert_host, sc.alert_signal
    key = f"confirm_ratio_{signal}"
    confirm_min = _th(key, 2.0)

    mcall = _calls(fl, [("alert metric", {"tool": "metric", "host": host, "name": signal})])
    base, inc = _row(mcall[0], "baseline")["mean"], _row(mcall[0], "incident")["mean"]
    ratio = round((base / max(inc, 1e-6)) if signal == "hit_rate" else inc / max(base, 1.0), 2)
    confirmed = ratio >= confirm_min
    c1 = nb.add("query", f"Confirm the alert: {host} {SIGNAL_LABEL[signal]}, baseline vs incident",
                queries=mcall, ratio=ratio, threshold=confirm_min, skill="alert-triage",
                finding=f"{SIGNAL_LABEL[signal]} is {ratio}x worse than baseline (mean {base} "
                        f"to {inc}); the skill 'alert-triage' confirms at {confirm_min}x: "
                        f"{'confirmed' if confirmed else 'not confirmed'}.")
    ecall = _calls(fl, [("changes in and just before the window", {"tool": "events"})])
    evs = ecall[0]["result"]["rows"]
    c2 = nb.add("query", "Changes and scheduled work around the window", queries=ecall,
                finding=(f"{len(evs)} event(s): " + "; ".join(
                    f"min {e['ts']} {e['host']} {e['kind']}: {e['detail']}" for e in evs)
                    if evs else "No changes or scheduled work in the window."))
    scall = _calls(fl, [("slow queries on the alerting host",
                         {"tool": "slow_queries", "host": host, "group_by": "fingerprint"})])
    top = scall[0]["result"]["rows"]
    nb.add("query", f"Slow-query log on {host}", queries=scall,
                finding=(f"Top fingerprint {top[0]['fingerprint']} is "
                         f"{int(top[0]['share'] * 100)}% of slow-query time." if top
                         else "No slow queries logged on this host."))

    board, claim = [], None
    tests = {"query-agent": [lambda: _test_index(fl, nb, host, scall[0])],
             "capacity-agent": [lambda: _test_conns(fl, nb, host),
                                lambda: _test_eviction(fl, nb, host)],
             "change-agent": [lambda: _test_lag(fl, nb, host), lambda: _test_drift(fl, nb, host)]}
    for agent, fns in tests.items():
        if not confirmed:
            board.append({"agent": agent, "state": "stood down", "cell": None,
                          "note": "The alert is not confirmed, so no hypothesis is claimed "
                                  "and nothing is tested."})
            continue
        results = [r for r in (f() for f in fns) if r]
        if not results:
            board.append({"agent": agent, "state": "n/a", "cell": None,
                          "note": f"No test applies to a {HOSTS[host]['engine']} host."})
            continue
        win = next((r for r in results if r[0]), None)
        ok, cell, loc = win or results[0]
        board.append({"agent": agent, "state": "supported" if win else "refuted",
                      "cell": cell["id"], "note": cell["finding"]})
        if win and claim is None:
            claim = {"cause": cell["cause"], "cell": cell["id"], **loc}

    if confirmed and claim:
        cause = claim["cause"]
        query_text = {"missing_index": "slow query release index sequential scan p95 cpu",
                      "replication_lag_batch": "replica lag bulk write job backfill throttle",
                      "cache_eviction": "cache hit rate memory full evicted keys resize",
                      "connection_leak": "connections max_connections application idle "
                                         "transaction cap",
                      "config_drift": "parameter terraform drift console change host slow",
                      }[cause]
        evidence = [c1["id"], c2["id"], claim["cell"]]
    else:
        cause, query_text = "false_alarm", "not confirmed false alarm maintenance window"
        claim = None
        evidence = [c1["id"], c2["id"]]
    hits = skills.search(query_text, 3)
    rec_skill = hits[0]["skill"] if hits else "alert-triage"
    rec = nb.add("skill", "Runbook skills retrieved for this finding",
                 hits=[{k: h[k] for k in ("skill", "heading", "score")} for h in hits],
                 finding=(f"Best match: skill '{rec_skill}', section '{hits[0]['heading']}'."
                          if hits else "No skill matched."))
    evidence.append(rec["id"])
    action_kind = skills.load()[rec_skill].get("action") if claim else None
    concl = {"verdict": "action" if action_kind else "no_action", "cause": cause,
             "host": host, "dimension": claim and claim["dimension"],
             "value": claim and claim["value"], "confirmed": confirmed,
             "skill": rec_skill, "evidence": evidence}
    concl["headline"] = _headline(sc, concl)
    proposal = _proposal(fl, action_kind, concl) if action_kind else None
    return {"scenario": scenario_id, "seed": seed, "alert": {
        "host": host, "signal": signal, "text": sc.blurb}, "cells": nb.cells, "board": board,
        "conclusion": concl, "proposal": proposal, "created": int(time.time())}


def _proposal(fl, kind: str, c: dict) -> dict:
    value = c["value"]
    p = {"kind": kind, "mutating": True, "status": "pending", "evidence": c["evidence"],
         "skill": c["skill"], "target": {"host": c["host"], "value": value}}
    if kind == "create_index":
        rec = planner.recommend(value)
        cols = rec["columns"]
        p.update(text=ACTION_TEXT[kind].format(table=rec["table"], cols=", ".join(cols)),
                 fix=",".join(cols), sql=planner.ddl(rec["table"], cols), table=rec["table"],
                 fingerprint=value, index_source="deterministic plan analysis",
                 plan={"before": rec["before"], "after": rec["after"], "gain": rec["gain"]})
    elif kind == "terraform_apply":
        host, param = value.split(":")
        p.update(text=ACTION_TEXT[kind].format(param=param, host=host), fix=value)
    elif kind == "resize_cache_node":
        p.update(text=ACTION_TEXT[kind].format(value=value), fix=f"{value}:maxmemory")
    else:
        p.update(text=ACTION_TEXT[kind].format(value=value), fix=value)
    return p


def _headline(sc, c) -> str:
    if c["verdict"] == "no_action":
        return (f"Alert on {c['host']} {SIGNAL_LABEL[sc.alert_signal]} is not a real incident: "
                "the change is small and matches scheduled work or noise. No action.")
    drift_host, _, drift_param = (c["value"] or "").partition(":")
    return {
        "missing_index": f"Cause: a new query ({c['value']}) has no usable index and scans the "
                         f"whole table on {c['host']}.",
        "replication_lag_batch": f"Cause: bulk job {c['value']} writes faster than "
                                 f"{c['host']} can apply.",
        "cache_eviction": f"Cause: {c['value']} is out of memory and evicting hot keys.",
        "connection_leak": f"Cause: {c['value']} holds most of {c['host']}'s connections.",
        "config_drift": f"Cause: {drift_param} on {drift_host} was "
                        "changed by hand and no longer matches Terraform.",
    }[c["cause"]]
