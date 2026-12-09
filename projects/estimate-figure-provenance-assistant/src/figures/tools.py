"""Tools the assistant may call. Each returns registered figures and an answer template; none writes."""

from . import data, registry
from .registry import Figure, Numberer

READ, PROPOSE = "read", "propose"
SPECS = {
    "unit_cost": {"kind": READ, "args": {"trade": data.TRADES, "kind": data.KINDS},
                  "what": "unit cost of a trade across past estimates of one building type"},
    "estimate_total": {"kind": READ, "args": {"estimate": None}, "what": "total of one estimate"},
    "explain_change": {"kind": READ, "args": {"estimate": None}, "what": "why an estimate changed between versions"},
    "check_estimate": {"kind": READ, "args": {"estimate": None}, "what": "stale prices and missing scope"},
    "propose_update": {"kind": PROPOSE, "args": {"estimate": None, "trade": data.TRADES, "pct": None},
                       "what": "propose a unit-cost change; a person approves it, the tool cannot apply it"},
}
NOT_ALLOWED = ("delete", "remove", "email", "send", "overwrite", "approve my own")


class ToolError(Exception):
    pass


def _est(eid: str):
    try:
        return data.latest(eid)
    except KeyError as e:
        raise ToolError(f"unknown estimate {eid}") from e


def _result(n: Numberer, text: str, rows: list[dict] | None = None, **kw) -> dict:
    return {"figures": n.items, "template": text, "rows": rows or [], **kw}


def unit_cost(trade: str, kind: str, drift: bool = False) -> dict:
    if trade not in data.TRADES or kind not in data.KINDS:
        raise ToolError("unknown trade or building type")
    n = Numberer()
    unit = data.PRIMARY_UNIT[trade]
    picked, rows, all_lines = [], [], []
    for eid in data.estimate_ids():
        est = data.latest(eid)
        if est.kind != kind:
            continue
        lines = registry.trade_lines(est, trade)
        if not lines:
            continue
        all_lines += lines
        ids = [ln.id for ln in lines]
        ref = n.add(f"{trade} unit cost, {est.name}", registry.unit_rate(lines), "rate", unit=unit,
                    definition=f"extended cost / quantity of {trade} lines in {unit}", sources=ids,
                    app_ref=("rate", est.id, est.version, trade))
        qty = sum(ln.qty for ln in lines)
        picked.append(f"{est.name} {ref}")
        rows.append({"estimate": est.name, "qty": f"{qty:,} {unit}", "rate": ref})
    if not picked:
        raise ToolError(f"no {kind} estimates with {trade}")
    avg = n.add(f"{trade} weighted average, {kind} jobs", registry.unit_rate(all_lines), "rate", unit=unit,
                definition="sum of extended cost / sum of quantity over all lines listed",
                sources=[ln.id for ln in all_lines])
    text = (f"{trade.capitalize()} on the {len(picked)} {kind} estimates: " + "; ".join(picked)
            + f". Weighted by quantity the average is {avg}.")
    return _result(n, text, rows)


def estimate_total(estimate: str, drift: bool = False) -> dict:
    est = _est(estimate)
    n = Numberer()
    tot = n.add(f"{est.name} total (v{est.version})", registry.total(est, drift), "cents",
                definition=registry.TOTAL_DEF, sources=[ln.id for ln in est.lines], app_ref=("total", est.id, est.version))
    dr = n.add(f"{est.name} direct cost", registry.direct(est), "cents", definition="sum of quantity x unit cost",
               sources=[ln.id for ln in est.lines])
    return _result(n, f"{est.name} (version {est.version}) totals {tot}, of which direct cost is {dr}.")


def explain_change(estimate: str, drift: bool = False) -> dict:
    new = _est(estimate)
    if new.version < 2:
        raise ToolError(f"{new.name} has only one version, nothing to compare")
    old = data.version(new.id, new.version - 1)
    n = Numberer()
    old_by = {(ln.csi, ln.desc): ln for ln in old.lines}
    changes = []
    for ln in new.lines:
        prev = old_by.get((ln.csi, ln.desc))
        delta = registry.extended(ln) - (registry.extended(prev) if prev else 0)
        if delta:
            why = ("new scope" if prev is None else
                   f"unit cost {data.usd(prev.unit_cents)} to {data.usd(ln.unit_cents)} per {ln.unit}")
            changes.append((delta, ln, why))
    changes.sort(key=lambda c: -abs(c[0]))
    t_old, t_new = registry.total(old, drift), registry.total(new, drift)
    a = n.add(f"{new.name} total, v{old.version}", t_old, "cents", definition=registry.TOTAL_DEF,
              sources=[ln.id for ln in old.lines], app_ref=("total", old.id, old.version))
    b = n.add(f"{new.name} total, v{new.version}", t_new, "cents", definition=registry.TOTAL_DEF,
              sources=[ln.id for ln in new.lines], app_ref=("total", new.id, new.version))
    d = n.add("change in total", t_new - t_old, "cents", definition="v-new total minus v-old total",
              sources=[ln.id for _, ln, _ in changes])
    parts, rows, direct_sum = [], [], 0
    for delta, ln, why in changes:
        direct_sum += delta
        ref = n.add(f"{ln.desc}: direct change", delta, "cents", definition="extended cost now minus before",
                    sources=[ln.id])
        parts.append(f"{ln.desc} {ref} ({why})")
        rows.append({"line": ln.desc, "change": ref, "why": why})
    mk = n.add("overhead, profit and contingency on the change", (t_new - t_old) - direct_sum, "cents",
               definition="change in total minus the direct changes above", sources=[])
    text = (f"{new.name} went from {a} to {b}, a change of {d}. Drivers, largest first: " + "; ".join(parts)
            + f". Overhead, profit and contingency add {mk}.")
    return _result(n, text, rows)


def check_estimate(estimate: str, drift: bool = False) -> dict:
    est = _est(estimate)
    n = Numberer()
    stale = [ln for ln in est.lines if ln.priced < data.STALE_AFTER]
    missing = [t for t in data.TRADES if not registry.trade_lines(est, t)]
    parts, rows = [], []
    if stale:
        amount = sum(registry.extended(ln) for ln in stale)
        ref = n.add("direct cost priced before " + data.STALE_AFTER, amount, "cents",
                    definition=f"extended cost of lines whose price date is before {data.STALE_AFTER}",
                    sources=[ln.id for ln in stale])
        parts.append(f"{len(stale)} line(s) were priced before {data.STALE_AFTER}, {ref} of direct cost")
        rows += [{"line": ln.desc, "change": f"priced {ln.priced}", "why": "outdated cost"} for ln in stale]
    for t in missing:
        parts.append(f"no {t} scope is priced")
        rows.append({"line": t, "change": "-", "why": "missing scope"})
    if not parts:
        return _result(n, f"{est.name}: no stale prices or missing scope found.")
    return _result(n, f"{est.name}: " + "; ".join(parts) + ".", rows)


def propose_update(estimate: str, trade: str, pct: int, drift: bool = False) -> dict:
    est = _est(estimate)
    if trade not in data.TRADES or not -50 <= pct <= 50 or pct == 0:
        raise ToolError("trade or percentage out of range (1 to 50 percent either way)")
    lines = registry.trade_lines(est, trade)
    if not lines:
        raise ToolError(f"{est.name} has no {trade} lines")
    n = Numberer()
    delta = sum(registry.extended(ln) * pct // 100 for ln in lines)
    now = registry.total(est, drift)
    after = registry.total_of_direct(registry.direct(est) + delta)
    if drift:
        after = registry.direct(est) + delta
    a = n.add(f"{est.name} total now", now, "cents", definition=registry.TOTAL_DEF, sources=[ln.id for ln in est.lines],
              app_ref=("total", est.id, est.version))
    b = n.add(f"{est.name} total if applied", after, "cents", definition=registry.TOTAL_DEF + ", after the change",
              sources=[ln.id for ln in lines])
    text = (f"Proposal: change {trade} unit costs by {pct:+d}% on {est.name}. The total would move from {a} to {b}. "
            "Nothing is applied until an estimator approves.")
    return _result(n, text, proposal={"estimate": est.id, "trade": trade, "pct": pct})


TOOLS = {"unit_cost": unit_cost, "estimate_total": estimate_total, "explain_change": explain_change,
         "check_estimate": check_estimate, "propose_update": propose_update}


def figure_dict(f: Figure) -> dict:
    return {"id": f.id, "name": f.name, "value": f.value, "shown": f.show(), "kind": f.kind,
            "definition": f.definition, "sources": f.sources}
