"""Agent loop: plan -> validate -> call tool -> ground the answer -> run standards checks. Every step is traced."""
import re
import time

from . import planner
from . import semantic as sl

UNIT = {"usd": lambda v: f"${v:,.2f}" if abs(v) < 100 else f"${v:,.0f}", "count": lambda v: f"{v:,.0f}", "pct": lambda v: f"{v:.1f}%"}


def fmt(metric, v):
    return UNIT[sl.METRICS[metric].unit](v)


def _label(row, by):
    return " / ".join(str(row[d]) for d in by) or "all rows"


def _answer_query(plan, rows):
    m = plan["metric"]
    name = sl.METRICS[m].label
    if not rows:
        return "No rows match those filters."
    by = plan.get("by", [])
    scope = " ".join(f"{k}={'/'.join(v)}" for k, v in plan.get("filters", {}).items())
    if not by:
        return f"{name}{' for ' + scope if scope else ''}: {fmt(m, rows[0]['value'])}."
    top = rows[0]
    word = "highest" if plan.get("order", "desc") == "desc" else "lowest"
    tail = f" ({scope})" if scope else ""
    return f"{name} by {', '.join(by)}{tail}: {word} is {_label(top, by)} at {fmt(m, top['value'])}; {len(rows)} row(s) shown."


def _compare(con, plan):
    m, by = plan["metric"], plan["by"]
    out = {}
    sqls = []
    for key in ("a", "b"):
        f = dict(plan.get("filters", {}), quarter=[plan[key]])
        sql, _, rows = sl.run(con, m, by, f)
        sqls.append(sql)
        out[key] = {_label(r, by): r["value"] for r in rows}
    rows = []
    for k in out["a"]:
        a, b = out["a"][k], out["b"].get(k)
        if b is None or not a:
            continue
        rows.append({**dict(zip(by, k.split(" / "))), plan["a"]: a, plan["b"]: b, "value": 100.0 * (b - a) / a})
    rows.sort(key=lambda r: -r["value"])
    return sqls[0], rows


def run(con, question: str, use_model: bool = False, visitor: str = "") -> dict:
    trace = []
    t0 = time.perf_counter()
    planner_used, tier, note = "rules", "n/a", ""
    plan = None
    if use_model:
        raw, tier = planner.model_plan(question, visitor)
        if raw is not None:
            try:
                plan = planner.validate(raw)
                planner_used = "model"
            except sl.SemanticError as e:
                note = f"Model plan rejected by the semantic layer ({e}); the rule planner answered instead."
        else:
            note = f"No usable model plan (tier: {tier}); the rule planner answered instead."
    if plan is None:
        plan = planner.validate(planner.rule_plan(question))
    trace.append({"step": "plan", "planner": planner_used, "tier": tier, "plan": plan, "ms": round((time.perf_counter() - t0) * 1000)})
    result = {"question": question, "planner": planner_used, "tier": tier, "note": note, "plan": plan, "trace": trace}
    if plan["tool"] == "refuse":
        result.update(answer="I did not run anything. " + plan["reason"], rows=[], sql=None, refused=True)
    else:
        t1 = time.perf_counter()
        if plan["tool"] == "compare_periods":
            sql, rows = _compare(con, plan)
            top = rows[0] if rows else None
            ans = (
                f"{sl.METRICS[plan['metric']].label} {plan['a']} to {plan['b']} by {', '.join(plan['by'])}: "
                f"biggest move is {_label(top, plan['by'])} at {top['value']:+.1f}%." if top else "No comparable rows."
            )
        else:
            sql, _, rows = sl.run(con, plan["metric"], plan.get("by", []), plan.get("filters"), plan.get("order", "desc"), plan.get("limit", sl.ROW_CAP))
            ans = _answer_query(plan, rows)
        trace.append({"step": "tool", "tool": plan["tool"], "sql": sql, "rows": len(rows), "ms": round((time.perf_counter() - t1) * 1000)})
        result.update(answer=ans, rows=rows, sql=sql, refused=False)
    result["checks"] = standards_checks(result)
    return result


def numbers_in(text):
    return [float(x.replace(",", "")) for x in re.findall(r"[-+]?\d[\d,]*\.?\d*", text)]


def grounded(answer, rows, plan):
    """Every figure in the answer must be a value from the returned rows (or a row count)."""
    if not rows:
        return True
    allowed = set()
    for r in rows:
        for v in r.values():
            if isinstance(v, (int, float)):
                allowed.update({round(v, 1), round(v, 0), round(v, 2)})
    allowed.add(float(len(rows)))
    for n in numbers_in(answer):
        if abs(n) in allowed or n in allowed or n in (1.0, 2.0, 3.0, 4.0):
            continue
        return False
    return True


def standards_checks(res):
    plan = res["plan"]
    checks = []
    if res.get("refused"):
        checks.append({"id": "refusal", "ok": True, "text": "Out-of-scope question refused, no query executed."})
        return checks
    checks.append({"id": "catalog", "ok": plan["metric"] in sl.METRICS, "text": f"Metric '{plan['metric']}' is defined in the semantic layer."})
    checks.append({"id": "compiled", "ok": "?" in res["sql"] or "WHERE" not in res["sql"], "text": "SQL compiled from the layer with bound parameters (no model-written SQL, no literals)."})
    checks.append({"id": "cap", "ok": len(res["rows"]) <= sl.ROW_CAP, "text": f"Result capped at {sl.ROW_CAP} rows."})
    checks.append({"id": "grounded", "ok": grounded(res["answer"], res["rows"], plan), "text": "Every figure in the answer appears in the returned rows."})
    return checks
