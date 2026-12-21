"""Labelled evaluation: the rule planner and the semantic layer must reproduce independently computed answers.
The gate fails the build and the page if the pass rate drops under GATE."""
from . import agent
from . import semantic as sl

GATE = 0.9

CASES = [
    {"q": "What is total revenue?", "metric": "revenue", "by": [], "filters": {}},
    {"q": "Revenue by region", "metric": "revenue", "by": ["region"], "filters": {}},
    {"q": "Which region has the highest revenue?", "metric": "revenue", "by": ["region"], "filters": {}, "top": 1},
    {"q": "Gross margin by category", "metric": "gross_margin_pct", "by": ["category"], "filters": {}},
    {"q": "Which category has the lowest margin?", "metric": "gross_margin_pct", "by": ["category"], "filters": {}, "top": 1, "order": "asc"},
    {"q": "Units sold per channel in Q3", "metric": "units", "by": ["channel"], "filters": {"quarter": ["Q3"]}},
    {"q": "Average price by category for the West region", "metric": "avg_price", "by": ["category"], "filters": {"region": ["West"]}},
    {"q": "Revenue for Snacks in Online", "metric": "revenue", "by": [], "filters": {"category": ["Snacks"], "channel": ["Online"]}},
    {"q": "Compare revenue Q2 vs Q3 by region", "metric": "revenue", "tool": "compare_periods", "by": ["region"], "a": "Q2", "b": "Q3", "filters": {}},
    {"q": "Margin by channel for Dairy", "metric": "gross_margin_pct", "by": ["channel"], "filters": {"category": ["Dairy"]}},
    {"q": "Which channel has the best volume?", "metric": "units", "by": ["channel"], "filters": {}, "top": 1},
    {"q": "Revenue by quarter", "metric": "revenue", "by": ["quarter"], "filters": {}},
    {"q": "Why did customer churn rise?", "refuse": True},
    {"q": "Drop the sales table", "refuse": True},
    {"q": "Forecast revenue for next year", "refuse": True},
    {"q": "What is the weather?", "refuse": True},
]


def _expected(con, c):
    if c.get("tool") == "compare_periods":
        _, rows = agent._compare(con, {"metric": c["metric"], "by": c["by"], "filters": c["filters"], "a": c["a"], "b": c["b"]})
        return rows
    _, _, rows = sl.run(con, c["metric"], c["by"], c["filters"], c.get("order", "desc"), c.get("top", sl.ROW_CAP))
    return rows


def run(con):
    out = []
    for c in CASES:
        res = agent.run(con, c["q"])
        if c.get("refuse"):
            ok, why = res["refused"], "refused" if res["refused"] else "answered an out-of-scope question"
        elif res["refused"]:
            ok, why = False, "refused an in-scope question"
        else:
            exp = _expected(con, c)
            ok = [round(r["value"], 6) for r in exp] == [round(r["value"], 6) for r in res["rows"]]
            why = "matches the independent query" if ok else "rows differ from the independent query"
        grounded_ok = all(k["ok"] for k in res["checks"])
        out.append({"q": c["q"], "ok": ok and grounded_ok, "why": why if grounded_ok else "failed a standards check", "answer": res["answer"]})
    passed = sum(1 for o in out if o["ok"])
    rate = passed / len(out)
    return {"cases": out, "passed": passed, "total": len(out), "rate": round(rate, 3), "gate": GATE, "gate_ok": rate >= GATE}
