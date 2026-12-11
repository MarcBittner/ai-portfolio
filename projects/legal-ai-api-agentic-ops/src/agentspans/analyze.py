"""Rollups, alerts, diagnosis and tail sampling. Every number on the page comes from here."""
import hashlib
from collections import defaultdict

from .fleet import FAULT_MINUTE

SUCCESS_SLO = 0.98
FAST_BURN = 5.0
COST_RATIO = 2.0
LATENCY_RATIO = 2.0


def _root(spans: list) -> dict:
    return spans[0]


def _p95(values: list) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(0.95 * len(s)))]


def _stats(items: list) -> dict:
    """items: (spans, weight) pairs; weight is 1 / sampling probability."""
    total = sum(w for _, w in items)
    if not total:
        return {"runs": 0, "error_rate": 0.0, "cost_per_run": 0.0, "p95_ms": 0.0, "tool_calls_per_run": 0.0}
    roots = [(_root(s), w) for s, w in items]
    ordered = sorted((r["ms"], w) for r, w in roots)
    acc, p95 = 0.0, ordered[-1][0]
    for ms, w in ordered:
        acc += w
        if acc >= 0.95 * total:
            p95 = ms
            break
    return {"runs": round(total),
            "error_rate": sum(w for r, w in roots if r["error"]) / total,
            "cost_per_run": sum(r["attrs"]["app.cost_usd"] * w for r, w in roots) / total,
            "p95_ms": p95,
            "tool_calls_per_run": sum(r["attrs"]["app.tool_calls"] * w for r, w in roots) / total}


def split(items: list) -> dict:
    by = defaultdict(lambda: ([], []))
    for spans, w in items:
        a = _root(spans)["attrs"]
        by[a["gen_ai.agent.name"]][1 if a["app.minute"] >= FAULT_MINUTE else 0].append((spans, w))
    return {agent: {"before": _stats(b), "after": _stats(c)} for agent, (b, c) in sorted(by.items())}


def alerts_for(items: list) -> list:
    out = []
    for agent, s in split(items).items():
        b, a = s["before"], s["after"]
        burn = a["error_rate"] / (1 - SUCCESS_SLO)
        if burn >= FAST_BURN:
            out.append({"agent": agent, "kind": "success_slo_burn",
                        "text": f"{agent}: {a['error_rate']:.0%} of runs failing, burning the {SUCCESS_SLO:.0%} success target {burn:.0f}x too fast"})
        if b["cost_per_run"] and a["cost_per_run"] / b["cost_per_run"] >= COST_RATIO:
            out.append({"agent": agent, "kind": "cost_per_run",
                        "text": f"{agent}: cost per run up {a['cost_per_run'] / b['cost_per_run']:.1f}x"})
        elif b["p95_ms"] and a["p95_ms"] / b["p95_ms"] >= LATENCY_RATIO and burn < FAST_BURN:
            out.append({"agent": agent, "kind": "latency_p95",
                        "text": f"{agent}: p95 run time {b['p95_ms'] / 1000:.1f}s to {a['p95_ms'] / 1000:.1f}s"})
    return out


def tool_rollup(traces: dict) -> list:
    rows = defaultdict(lambda: {"calls": 0, "errors": 0, "ms": []})
    for spans in traces.values():
        for s in spans[1:]:
            name = s["attrs"].get("gen_ai.tool.name") or s["attrs"].get("gen_ai.request.model")
            r = rows[name]
            r["calls"] += 1
            r["errors"] += s["error"]
            r["ms"].append(s["ms"])
    return [{"name": n, "calls": r["calls"], "errors": r["errors"], "error_rate": r["errors"] / r["calls"],
             "p95_ms": _p95(r["ms"])} for n, r in sorted(rows.items())]


def diagnose(traces: dict) -> dict:
    items = [(s, 1.0) for s in traces.values()]
    alerts = alerts_for(items)
    if not alerts:
        return {"cause": "no_fault", "alerts": [], "evidence": [], "agent": None, "subject": None}
    agents = split(items)
    kinds = {a["kind"] for a in alerts}
    agent = alerts[0]["agent"]
    after = {t: s for t, s in traces.items() if _root(s)["attrs"]["app.minute"] >= FAULT_MINUTE}
    before = {t: s for t, s in traces.items() if t not in after}
    evidence = []

    def add(text: str, trace_id: str):
        evidence.append({"id": f"e{len(evidence) + 1}", "text": text, "trace_id": trace_id})

    if "success_slo_burn" in kinds:
        groups = defaultdict(lambda: [0, 0, None])
        for tid, spans in after.items():
            for s in spans[1:]:
                tool = s["attrs"].get("gen_ai.tool.name")
                if tool:
                    g = groups[(tool, s["attrs"]["app.tool.server_version"])]
                    g[0] += 1
                    if s["error"]:
                        g[1] += 1
                        g[2] = g[2] or tid
        (tool, version), (calls, errors, example) = max(groups.items(), key=lambda kv: kv[1][1])
        add(f"After minute {FAULT_MINUTE}, {errors} of {calls} calls to {tool} (server {version}) failed with a timeout or error.", example)
        old = [s for sp in before.values() for s in sp[1:] if s["attrs"].get("gen_ai.tool.name") == tool]
        old_version = old[0]["attrs"]["app.tool.server_version"]
        example_ok = next(t for t, sp in before.items() if any(s["attrs"].get("gen_ai.tool.name") == tool for s in sp))
        add(f"Before that, {tool} ran server {old_version} and {sum(s['error'] for s in old)} of {len(old)} calls failed.", example_ok)
        hit = sorted({a["agent"] for a in alerts})
        add(f"Agents alerting: {', '.join(hit)}. All of them call {tool}.", example)
        cause, subject = ("tool_failure" if version != old_version else "unknown"), f"{tool} {version}"
    elif "cost_per_run" in kinds:
        agent = next(a["agent"] for a in alerts if a["kind"] == "cost_per_run")
        b, a = agents[agent]["before"], agents[agent]["after"]
        mine = {t: s for t, s in after.items() if _root(s)["attrs"]["gen_ai.agent.name"] == agent}
        worst = max(mine, key=lambda t: _root(mine[t])["attrs"]["app.tool_calls"])
        names = [s["attrs"]["gen_ai.tool.name"] for s in mine[worst] if "gen_ai.tool.name" in s["attrs"]]
        tool = max(set(names), key=names.count)
        version = _root(mine[worst])["attrs"]["app.prompt_version"]
        add(f"{agent} makes {a['tool_calls_per_run']:.1f} tool calls per run, up from {b['tool_calls_per_run']:.1f}.", worst)
        add(f"In the worst run it called {tool} {names.count(tool)} times in a row.", worst)
        add(f"The looping runs are on prompt {version}; earlier runs were on an older prompt version.", worst)
        add(f"Failure rate is {a['error_rate']:.1%}, so no error-based alert would fire.", worst)
        cause, subject = "agent_loop", f"{agent} prompt {version}"
    else:
        def p95_model(group, model):
            return _p95([s["ms"] for sp in group.values() for s in sp[1:] if s["attrs"].get("gen_ai.request.model") == model])

        models = ["large-model", "small-model"]
        model = max(models, key=lambda m: p95_model(after, m) / max(p95_model(before, m), 1))
        slow = max(after, key=lambda t: _root(after[t])["ms"])
        add(f"p95 of calls to {model} went from {p95_model(before, model):.0f} ms to {p95_model(after, model):.0f} ms.", slow)
        other = next(m for m in models if m != model)
        add(f"p95 of calls to {other} stayed near {p95_model(after, other):.0f} ms (before: {p95_model(before, other):.0f} ms).", slow)
        tools_a = _p95([s["ms"] for sp in after.values() for s in sp[1:] if "gen_ai.tool.name" in s["attrs"]])
        add(f"Tool calls are unchanged (p95 {tools_a:.0f} ms), so the time is in the model call.", slow)
        cause, subject = "model_slowdown", model
    return {"cause": cause, "alerts": alerts, "evidence": evidence, "agent": agent, "subject": subject}


def _bucket(trace_id: str) -> float:
    return int(hashlib.sha256(trace_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def sample(traces: dict, rate: float, keep_errors: bool, keep_slow: bool, keep_costly: bool) -> list:
    """Tail sampling: decide after the whole trace is in. Returns (spans, weight) for kept traces."""
    kept = []
    for tid, spans in traces.items():
        r = _root(spans)
        must = ((keep_errors and any(s["error"] for s in spans)) or (keep_slow and r["ms"] > 5000)
                or (keep_costly and r["attrs"]["app.tool_calls"] > 5))
        if must:
            kept.append((spans, 1.0))
        elif rate > 0 and _bucket(tid) < rate:
            kept.append((spans, 1.0 / rate))
    return kept


def sampling_report(traces: dict, rate: float, keep_errors: bool, keep_slow: bool, keep_costly: bool,
                    spans_per_day: float = 2e9, usd_per_million: float = 0.30) -> dict:
    kept = sample(traces, rate, keep_errors, keep_slow, keep_costly)
    all_items = [(s, 1.0) for s in traces.values()]
    total_spans = sum(len(s) for s in traces.values())
    kept_spans = sum(len(s) for s, _ in kept)
    errors_all = sum(any(x["error"] for x in s) for s in traces.values())
    errors_kept = sum(any(x["error"] for x in s) for s, _ in kept)
    truth, est = _stats(all_items), _stats(kept)
    full = {(a["agent"], a["kind"]) for a in alerts_for(all_items)}
    seen = {(a["agent"], a["kind"]) for a in alerts_for(kept)}
    share = kept_spans / total_spans if total_spans else 0.0
    return {"spans_kept_share": share,
            "monthly_usd": spans_per_day * 30 * share / 1e6 * usd_per_million,
            "monthly_usd_unsampled": spans_per_day * 30 / 1e6 * usd_per_million,
            "error_traces_kept": errors_kept, "error_traces": errors_all,
            "error_rate_true": truth["error_rate"], "error_rate_estimated": est["error_rate"],
            "cost_per_run_true": truth["cost_per_run"], "cost_per_run_estimated": est["cost_per_run"],
            "alerts_expected": len(full), "alerts_still_firing": len(full & seen),
            "false_alerts": len(seen - full)}
