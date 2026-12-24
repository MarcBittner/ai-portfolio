"""Decide whether a plan of changes may go ahead, judged on every recorded request."""
import json
import math
import time
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations

from .replay import Plan, critical_path, nodes, replay
from .standards import Standards
from .traces import BadInput, Span

MAX_CHANGES = 6
Z = 1.645  # one-sided 95%


@lru_cache(maxsize=256)
def _cdf(n: int, late_pct: float) -> tuple[float, ...]:
    p, total, out = late_pct / 100, 0.0, []
    for k in range(n + 1):
        total += math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                          + k * math.log(p) + (n - k) * math.log1p(-p))
        out.append(total)
        if total > 0.96:
            break
    return tuple(out)


def allowed_late(n: int, on_time_pct: float) -> int:
    """The most late requests in n that still show, with 95% confidence, that the promise is kept. -1: n too small."""
    return sum(c <= 0.05 for c in _cdf(n, round(100 - on_time_pct, 6))) - 1


def rollback_at(n: int, on_time_pct: float) -> int:
    """The fewest late requests in n that show, with 95% confidence, that the promise is broken."""
    return next(k for k, c in enumerate(_cdf(n, round(100 - on_time_pct, 6))) if 1 - c <= 0.05) + 1


def lower_bound(passed: int, cases: int) -> float:
    """Wilson lower bound of a pass rate, in percent."""
    p, z2 = passed / cases, Z * Z
    mid = p + z2 / (2 * cases)
    return 100 * (mid - Z * math.sqrt(p * (1 - p) / cases + z2 / (4 * cases * cases))) / (1 + z2 / cases)


def quantile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)] if ordered else 0.0


def walk(span: Span):
    yield span
    for k in span.kids:
        yield from walk(k)


def label(c: dict) -> str:
    where = f", for {c['journey']} only" if c.get("journey") else ", for every journey" if c["kind"] == "timeout" else ""
    if c["kind"] == "timeout":
        return f"Give up on {c['step']} after {seconds(c['ms'])}{where}"
    if c["kind"] == "attempts":
        tries = "1 attempt" if c["max"] == 1 else f"{c['max']} attempts"
        return f"Allow {tries} at {c['step']}"
    if c["kind"] == "early":
        return f"Start {c['step']} as soon as what it needs is ready"
    return f"Use {c['model']} for {c['step']}"


def seconds(ms: float) -> str:
    text = f"{ms / 1000:.2f}".rstrip("0").rstrip(".")
    return f"{text} s"


def check_changes(changes, spans: dict[str, list[Span]], standards: Standards) -> list[dict]:
    if not isinstance(changes, list) or len(changes) > MAX_CHANGES:
        raise BadInput(f"A plan is a list of at most {MAX_CHANGES} changes.")
    names, models, out, seen = {j.name for j in standards.journeys}, {m.name for m in standards.models}, [], set()
    for c in changes:
        if not isinstance(c, dict) or c.get("kind") not in ("timeout", "attempts", "early", "model"):
            raise BadInput("A change must be a timeout, attempts, early or model.")
        step, kind = c.get("step"), c["kind"]
        if not isinstance(step, str) or step not in spans:
            raise BadInput(f"No recorded request has a step called {str(step)[:80]!r}.")
        clean = {"kind": kind, "step": step}
        if kind == "timeout":
            ms = c.get("ms")
            if isinstance(ms, bool) or not isinstance(ms, int | float) or not 1 <= ms <= 3_600_000:
                raise BadInput("A timeout must be between 1 ms and one hour.")
            if c.get("journey") and c["journey"] not in names:
                raise BadInput(f"The standards file has no journey called {str(c['journey'])[:80]!r}.")
            clean |= {"ms": ms, "journey": c.get("journey") or None}
        elif kind == "attempts":
            n = c.get("max")
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 20:
                raise BadInput("The number of attempts must be a whole number from 1 to 20.")
            clean["max"] = n
        elif kind == "model":
            if c.get("model") not in models:
                raise BadInput(f"The standards file has no model called {str(c.get('model'))[:80]!r}.")
            clean["model"] = c["model"]
        key = (kind, step, clean.get("journey"))
        if key in seen:
            raise BadInput(f"The plan sets the same thing twice: {label(clean)}.")
        seen.add(key)
        out.append(clean)
    return out


def refusal(c: dict, traces: list[Span], standards: Standards) -> str:
    """Why this change may not be made, whatever it does for speed."""
    if c["kind"] == "model":
        run = next((q for q in standards.quality if q.task == c["step"] and q.model == c["model"]), None)
        if run is None:
            return f"{c['model']} has no evaluation result for {c['step']}. Run one before switching."
        weak = [s for s in run.slices if lower_bound(s.passed, s.cases) < run.bar_pct]
        if weak:
            passed, cases = sum(s.passed for s in run.slices), sum(s.cases for s in run.slices)
            s = min(weak, key=lambda s: lower_bound(s.passed, s.cases))
            hides = (f" The average over all cases, {100 * passed / cases:.1f}%, hides this."
                     if 100 * passed / cases >= run.bar_pct else "")
            return (f"{c['model']} is not proven on \"{s.name}\" for {c['step']}: {s.passed} of {s.cases} right "
                    f"({100 * s.passed / s.cases:.1f}%), and the bar is {run.bar_pct:g}% with 95% confidence.{hides}")
    if c["kind"] == "early":
        entry = next((s for s in standards.steps if s.step == c["step"]), None)
        if entry is None or entry.needs is None:
            return f"What {c['step']} needs is not written down. Its owner must fill in needs before it may start early."
        for root in traces:
            present = {s.step for s in walk(root)}
            for s in walk(root):
                siblings = {k.step for k in s.kids}
                if c["step"] in siblings and (present & set(entry.needs)) - siblings:
                    return f"{c['step']} needs a step that another caller starts, so this replay cannot judge it."
    return ""


def split_budget(waits: list[dict[str, float]], promise: float, own: list[dict[str, float]] | None = None) -> dict | None:
    """One budget per step, at the highest rank all steps can share while the budgets still fit in the promise.

    A step that runs beside a slower one adds no wait at that rank. It gets a limit from its own working time (own)
    instead, which is not part of the total.
    """
    steps = sorted({s for w in waits for s in w})
    columns = {s: sorted(math.ceil(w.get(s, 0) / 10 - 1e-9) * 10 for w in waits) for s in steps}
    for rank in range(len(waits) - 1, -1, -1):
        budgets = {s: columns[s][rank] for s in steps}
        if sum(budgets.values()) <= promise:
            beside = {}
            for s in [s for s in steps if own and budgets[s] == 0]:
                beside[s] = sorted(math.ceil(o.get(s, 0) / 10 - 1e-9) * 10 for o in own)[rank]
            kept = [all(w.get(s, 0) <= b for s, b in budgets.items() if s not in beside)
                    and all(own[i].get(s, 0) <= b for s, b in beside.items()) for i, w in enumerate(waits)]
            return {"budgets": {s: b for s, b in budgets.items() if s not in beside}, "beside": beside,
                    "total": sum(budgets.values()), "inside_pct": 100 * sum(kept) / len(waits),
                    "late_inside": sum(k and sum(w.values()) > promise for k, w in zip(kept, waits, strict=True))}
    return None


def _plan(changes: list[dict], journey: str, standards: Standards) -> Plan:
    plan = Plan(needs={s.step: s.needs or [] for s in standards.steps})
    for c in changes:
        if c["kind"] == "timeout" and c["journey"] in (None, journey):
            plan.timeouts[c["step"]] = min(c["ms"], plan.timeouts.get(c["step"], math.inf))
        elif c["kind"] == "attempts":
            plan.attempts[c["step"]] = c["max"]
        elif c["kind"] == "early":
            plan.early.add(c["step"])
        elif c["kind"] == "model":
            m = next(m for m in standards.models if m.name == c["model"])
            plan.models[c["step"]] = (m.name, m.first_token_ms, m.tokens_per_s)
    return plan


def grouped(traces: list[Span], standards: Standards) -> dict[str, list[Span]]:
    roots = {j.root: j.name for j in standards.journeys}
    out: dict[str, list[Span]] = {j.name: [] for j in standards.journeys}
    for t in traces:
        if t.step in roots:
            out[roots[t.step]].append(t)
    if not any(out.values()):
        found = ", ".join(sorted({t.step for t in traces})[:5]) or "none"
        raise BadInput(f"No request matches a journey in the standards file. First steps found in the traces: {found}.")
    return out


def by_step(traces: list[Span]) -> dict[str, list[Span]]:
    out = defaultdict(list)
    for t in traces:
        for s in walk(t):
            out[s.step].append(s)
    return out


def _judge(journey, results, prices) -> dict:
    """The four checks for one journey. results are replayed requests."""
    n = len(results)
    times = [r.end for r in results]
    late = sum(t > journey.promise_ms for t in times)
    handed = 100 * sum(r.failed for r in results) / n if n else 0.0
    costs = []
    for r in results:
        usd = 0.0
        for k in nodes(r):
            if k.model in prices:
                m = prices[k.model]
                usd += (k.span.tokens_in * m.usd_per_m_input + k.span.tokens_out * m.usd_per_m_output) / 1e6
        costs.append(usd)
    cost = sum(costs) / n if n else 0.0
    allowed = allowed_late(n, journey.on_time_pct)
    if n and late <= allowed:
        time = "holds"
    elif not n or 100 * late / n <= 100 - journey.on_time_pct:
        time = "unproven"
    else:
        time = "misses"
    why = []
    if not n:
        why.append("no request of this journey was recorded")
    elif allowed < 0:
        why.append(f"{n} requests are too few to show that {journey.on_time_pct:g}% are on time")
    elif time != "holds":
        why.append(f"{late} of {n} are late, and at most {allowed} may be to prove {journey.on_time_pct:g}% on time")
    if handed > journey.max_handover_pct:
        why.append(f"{handed:.1f}% end with a person, and the limit is {journey.max_handover_pct:g}%")
    if journey.max_cost_usd is not None and cost > journey.max_cost_usd:
        why.append(f"model cost is ${cost:.4f} a request, and the limit is ${journey.max_cost_usd:g}")
    return {"name": journey.name, "promise_ms": journey.promise_ms, "on_time_pct": journey.on_time_pct, "n": n,
            "late": late, "allowed": allowed, "time": time, "p50": quantile(times, 0.5),
            "p95": quantile(times, 0.95), "provable_ms": sorted(times)[n - 1 - allowed] if allowed >= 0 else None,
            "handover_pct": handed, "max_handover_pct": journey.max_handover_pct,
            "cost": cost, "max_cost_usd": journey.max_cost_usd, "ok": not why, "why": why}


def judge(groups: dict[str, list[Span]], standards: Standards, changes: list[dict]):
    prices = {m.name: m for m in standards.models}
    results = {}
    for j in standards.journeys:
        plan = _plan(changes, j.name, standards)
        results[j.name] = [replay(t, plan) for t in groups[j.name]]
    return [_judge(j, results[j.name], prices) for j in standards.journeys], results


def _own_time(s) -> float:
    free, upto = s.end - s.start, s.start
    for k in sorted(s.kids, key=lambda k: k.start):  # a replay can move a step before its neighbours
        if k.end > upto:
            free -= k.end - max(k.start, upto)
            upto = k.end
    return free


def _waits(node) -> tuple[dict[str, float], dict[str, float]]:
    total, wasted = defaultdict(float), defaultdict(float)
    for step, a, b, failed in critical_path(node):
        total[step] += b - a
        if failed:
            wasted[step] += b - a
    return dict(total), dict(wasted)


def _own_by_step(node) -> dict[str, float]:
    out = defaultdict(float)
    for n in nodes(node):
        out[n.span.step] += _own_time(n)
    return dict(out)


def _steps(groups, spans, standards, before, after, ok) -> tuple[list[dict], dict]:
    """What each owner sees on their own dashboard, next to what the late requests really waited for."""
    entries = {s.step: s for s in standards.steps}
    used = {s.step for ts in groups.values() for t in ts for s in walk(t)}
    limits = {j.name: j.promise_ms for j in standards.journeys}
    late, wasted, count = Counter(), Counter(), 0
    for name, results in before.items():
        for r in results:
            if r.end > limits[name]:
                count += 1
                total, lost = _waits(r)
                late.update(total)
                wasted.update(lost)
    budgets = {}
    if ok:
        for name, results in after.items():
            budgets[name] = split_budget([_waits(r)[0] for r in results], limits[name],
                                         [_own_by_step(r) for r in results])
    rows = []
    for step in used:
        own = quantile([_own_time(s) for s in spans[step]], 0.95)
        budget = entries[step].budget_ms if step in entries else None
        rows.append({"step": step, "team": spans[step][0].team, "calls": len(spans[step]), "own_p95": own,
                     "budget_ms": budget, "inside_budget": budget is not None and own <= budget,
                     "late_wait": late[step] / count if count else 0.0,
                     "late_failed": wasted[step] / count if count else 0.0,
                     "needs": entries[step].needs if step in entries else None,
                     "new_budgets": [{"journey": n, "ms": b[part][step], "beside": part == "beside"}
                                     for n, b in budgets.items() if b for part in ("budgets", "beside")
                                     if step in b[part]]})
    rows.sort(key=lambda r: (-r["late_wait"], r["step"]))
    totals = {n: {k: b[k] for k in ("total", "inside_pct", "late_inside")} for n, b in budgets.items() if b}
    return rows, totals


def _layers(traces: list[Span]) -> list[dict]:
    """Two layers that both retry the same work multiply each other."""
    pairs, most = Counter(), Counter()

    def go(s: Span, above: tuple[str, ...]):
        if s.attempt:
            for a in above:
                pairs[(a, s.step)] += 0
        for k in s.kids:
            go(k, above + ((s.step,) if s.step in retried else ()))

    retried = {s.step for t in traces for s in walk(t) if s.attempt}
    for t in traces:
        go(t, ())
        for step, n in Counter(s.step for s in walk(t) if s.attempt is not None).items():
            most[step] = max(most[step], n)
    return [{"outer": a, "inner": b, "most_calls": most[b]} for a, b in sorted(pairs) if a != b]


def _team(change: dict, traces: list[Span], spans) -> str:
    if change["kind"] == "early":  # the caller decides when a step starts
        for t in traces:
            for s in walk(t):
                if any(k.step == change["step"] for k in s.kids):
                    return s.team
    return spans[change["step"]][0].team


def _pick(results, promise: float) -> dict:
    """Requests worth looking at: ordinary, at the 95th percentile, slowest."""
    order = sorted(range(len(results)), key=lambda i: results[i].end)
    n = len(order)
    return {"typical": order[(n - 1) // 2], "95th percentile": order[max(0, math.ceil(.95 * n) - 1)],
            "slowest": order[-1]} if n else {}


def drawing(node) -> dict:
    """One request as rows for the timeline: every call, and the pieces of it that were waited for."""
    waited = defaultdict(list)
    for step, a, b, _ in critical_path(node):
        waited[step].append((a, b))
    rows = []

    def add(n, depth):
        rows.append({"step": n.span.step, "team": n.span.team, "depth": depth, "start": n.start, "end": n.end,
                     "failed": n.failed, "cut": n.cut, "attempt": n.span.attempt,
                     "waited": [(max(a, n.start), min(b, n.end)) for a, b in waited[n.span.step]
                                if a < n.end and b > n.start]})
        for k in n.kids:
            add(k, depth + 1)

    add(node, 0)
    return {"end": node.end, "failed": node.failed, "rows": rows[:80], "hidden": max(0, len(rows) - 80)}


def evaluate(traces: list[Span], standards: Standards, changes: list) -> dict:
    groups, spans = grouped(traces, standards), by_step(traces)
    changes = check_changes(changes, spans, standards)
    refusals = [r for c in changes if (r := refusal(c, traces, standards))]
    today, before = judge(groups, standards, [])
    judged, after = judge(groups, standards, changes) if changes else (today, before)
    # A change that moves no request and costs nothing less has no effect worth a team's week.
    idle = []
    for c in changes:
        alone, moved = judge(groups, standards, [c])
        if [x["cost"] for x in alone] == [x["cost"] for x in today] and all(
                abs(a.end - b.end) < 0.5 and a.failed == b.failed for n in before
                for a, b in zip(before[n], moved[n], strict=True)):
            idle.append(label(c))
    ok = all(j["ok"] for j in judged)
    verdict = "refused" if refusals else "go" if ok else "no"
    steps, totals = _steps(groups, spans, standards, before, after, verdict == "go")
    matched = sum(map(len, groups.values()))
    examples = {}
    for j in standards.journeys:
        if before[j.name]:
            examples[j.name] = {k: {"before": drawing(before[j.name][i]), "after": drawing(after[j.name][i])}
                                for k, i in _pick(before[j.name], j.promise_ms).items()}
    return {"verdict": verdict, "refusals": refusals, "idle": idle, "today": today, "journeys": judged,
            "changes": [c | {"label": label(c), "team": _team(c, traces, spans)} for c in changes],
            "steps": steps, "budget_totals": totals, "layers": _layers(traces), "examples": examples,
            "requests": matched, "unmatched": len(traces) - matched,
            "rollback": {j.name: rollback_at(100, j.on_time_pct) for j in standards.journeys},
            "choices": candidates(traces, standards, groups, spans)}


def _round_up(ms: float) -> int:
    grid = 250 if ms > 2000 else 50 if ms > 400 else 5
    return max(grid, math.ceil(ms / grid) * grid)


def _held_back(k: Span, earlier: list[Span], needs: list[str]) -> bool:
    """The call this one waited for last is not one whose answer it needs."""
    done = [j for j in earlier if j.end <= k.start + 0.001]
    return bool(done) and max(done, key=lambda j: j.end).step not in {*needs, k.step}


def candidates(traces, standards, groups, spans) -> list[dict]:
    """Changes worth trying for the journeys that fail today, read off the recording and the standards file."""
    out: list[dict] = []
    several = len(groups) > 1
    failing_now = {j["name"] for j in judge(groups, standards, [])[0] if not j["ok"]}
    groups = {n: ts for n, ts in groups.items() if n in failing_now} or groups
    names = {t.trace: n for n, ts in groups.items() for t in ts}
    # Only the innermost failing step can time out by itself; its callers only pass the failure on.
    failing = {s.step for ts in groups.values() for t in ts for s in walk(t)
               if s.failed and s is not t and not any(k.failed for k in s.kids)}
    for step in sorted(failing):
        caps = {}
        for name in groups:
            good = [s.end - s.start for s in spans[step] if not s.failed and names.get(s.trace) == name]
            bad = [s for s in spans[step] if s.failed and names.get(s.trace) == name]
            if good and bad:
                caps[name] = sorted({_round_up(quantile(good, q)) for q in (0.97, 0.99, 1.0)})
        for name, values in caps.items():
            out += [{"kind": "timeout", "step": step, "ms": v, "journey": name} for v in values]
        if several and caps:
            out.append({"kind": "timeout", "step": step, "ms": min(min(v) for v in caps.values()), "journey": None})
    retried = {s.step for ts in groups.values() for t in ts for s in walk(t) if s.attempt}
    out += [{"kind": "attempts", "step": s, "max": 1} for s in sorted(retried)]
    for entry in standards.steps:
        if entry.needs is not None and entry.step in spans and any(
                k.step == entry.step and _held_back(k, s.kids[:i], entry.needs)
                for ts in groups.values() for t in ts for s in walk(t) for i, k in enumerate(s.kids)):
            out.append({"kind": "early", "step": entry.step})
    current = defaultdict(set)
    for ts in groups.values():
        for t in ts:
            for s in walk(t):
                for m in {k.model for k in walk(s) if k.model}:
                    current[s.step].add(m)
    out += [{"kind": "model", "step": q.task, "model": q.model} for q in standards.quality
            if q.task in spans and current[q.task] and current[q.task] != {q.model}
            and any(m.name == q.model for m in standards.models)]
    return [c | {"label": label(c), "team": _team(c, traces, spans)} for c in out[:40]]


def shortfall(judged: list[dict]) -> float:
    """How far a plan is from holding: one for each broken check, plus how far each limit is overrun."""
    total = 0.0
    for j in judged:
        total += len(j["why"]) + max(0, j["late"] - max(0, j["allowed"])) / max(1, j["n"])
        total += max(0, j["handover_pct"] - j["max_handover_pct"]) / 100
        if j["max_cost_usd"] is not None:
            total += max(0, j["cost"] / j["max_cost_usd"] - 1)
    return total


def search(traces: list[Span], standards: Standards, budget: int = 160, max_seconds: float = 15) -> dict:
    """Try the changes alone, in pairs and then in threes; keep the plan that asks the fewest teams to move."""
    groups, spans = grouped(traces, standards), by_step(traces)
    options = candidates(traces, standards, groups, spans)
    blocked = {o["label"]: r for o in options if (r := refusal(o, traces, standards))}
    holding, alone, tested, closest = [], [], 0, None
    cut_short, stop_at = False, time.monotonic() + max_seconds
    for size in (1, 2, 3):
        if size == 3 and holding:
            break
        for combo in combinations(options, size):
            if len({(c["kind"], c["step"], c.get("journey")) for c in combo}) < size:
                continue
            if size > 1 and any(c["label"] in blocked for c in combo):
                continue
            if tested >= budget or time.monotonic() > stop_at:
                cut_short = True
                break
            tested += 1
            judged, _ = judge(groups, standards, list(combo))
            ok = all(j["ok"] for j in judged)
            why = [f"{j['name']}: {w}" for j in judged for w in j["why"]]
            if size == 1:
                stop = blocked.get(combo[0]["label"])
                alone.append({**combo[0], "ok": ok and not stop, "refused": bool(stop), "why": [stop] if stop else why})
            if any(c["label"] in blocked for c in combo):
                continue
            missing = shortfall(judged)
            if closest is None or missing < closest["missing"] - 1e-9:
                closest = {"changes": list(combo), "missing": missing, "why": why}
            if ok:
                late = sum(j["late"] for j in judged) / max(1, sum(j["n"] for j in judged))
                holding.append({"changes": list(combo), "teams": sorted({c["team"] for c in combo}),
                                "late_pct": 100 * late, "handover_pct": max(j["handover_pct"] for j in judged),
                                "cost": sum(j["cost"] for j in judged)})
    holding.sort(key=lambda h: (len(h["teams"]), len(h["changes"]), round(h["handover_pct"], 3), h["late_pct"],
                                h["cost"]))
    already = all(j["ok"] for j in judge(groups, standards, [])[0])
    return {"tested": tested, "holding": len(holding), "best": holding[:3], "closest": closest, "alone": alone, "already": already,
            "cut_short": cut_short}


def starter(traces: list[Span]) -> str:
    """A first standards file for the reader's own traces, with the gaps only a person can fill marked."""
    roots, spans = defaultdict(list), by_step(traces)
    for t in traces:
        roots[t.step].append(t.end)
    out = ["# Written from your traces. Replace each promise_ms with what you promised your customer.", "journeys:"]
    for root, times in sorted(roots.items(), key=lambda kv: -len(kv[1]))[:20]:
        out.append(f"  - {{name: {_quoted(root)}, root: {_quoted(root)}, promise_ms: {max(1, round(quantile(times, .95)))}"
                   ", on_time_pct: 95, max_handover_pct: 3}  # today's 95th percentile")
    out += ["", "# Add needs: [steps] to a step once its owner confirms what it waits for. [] means nothing.", "steps:"]
    out += [f"  - {{step: {_quoted(s)}}}" for s in sorted(spans)[:200]]
    models = sorted({s.model for ss in spans.values() for s in ss if s.model})
    if models:
        out += ["", "# Prices and speeds are unknown until you fill them in.", "models:"]
        out += [f"  - {{name: {_quoted(m)}, usd_per_m_input: 0, usd_per_m_output: 0, first_token_ms: 500, "
                "tokens_per_s: 50}" for m in models[:50]]
    return "\n".join(out) + "\n"


def _quoted(text: str) -> str:
    return json.dumps(text)
