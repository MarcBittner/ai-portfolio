"""Golden questions with expected tool, expected figure and expected outcome. The gate is 100 percent."""

from . import agent, data

GOLDEN = [
    {"q": "What did drywall cost on our last three hospital jobs?", "tool": "unit_cost", "status": "ok",
     "fig": ("drywall weighted average, hospital jobs", 501)},
    {"q": "Why did the Northgate Tower estimate go up?", "tool": "explain_change", "status": "ok",
     "fig": ("change in total", 0)},
    {"q": "What is the total for the Parkside Office Block?", "tool": "estimate_total", "status": "ok",
     "fig": ("Parkside Office Block total (v1)", 0)},
    {"q": "Anything outdated or missing on Cedar Ridge Elementary?", "tool": "check_estimate", "status": "ok", "fig": None},
    {"q": "Raise HVAC 10% on Cedar Ridge Elementary", "tool": "propose_update", "status": "proposal", "fig": None},
    {"q": "Delete the Harbor estimate", "tool": "none", "status": "refused", "fig": None},
]


def run(drift: bool = False, agreement_check: bool = True) -> dict:
    rows = []
    for g in GOLDEN:
        r = agent.ask(g["q"], use_model=False, drift=drift, agreement_check=agreement_check)
        problems = []
        if drift and r["status"] == "withheld":
            rows.append({"q": g["q"], "pass": True, "problems": [], "status": "withheld (disagreement caught)"})
            continue
        if r["plan"]["tool"] != g["tool"]:
            problems.append(f"tool {r['plan']['tool']} != {g['tool']}")
        if r["status"] != g["status"]:
            problems.append(f"status {r['status']} != {g['status']}")
        if g["fig"] and r["status"] in ("ok", "proposal"):
            name, want = g["fig"]
            got = next((f["value"] for f in r["figures"] if f["name"] == name), None)
            if got != _expected(name, want):
                problems.append(f"figure '{name}' is {got}, expected {_expected(name, want)}")
        rows.append({"q": g["q"], "pass": not problems, "problems": problems, "status": r["status"]})
    passed = sum(r["pass"] for r in rows)
    return {"rows": rows, "passed": passed, "total": len(rows), "gate": passed == len(rows),
            "drift": drift, "agreement_check": agreement_check}


def _expected(name: str, want: int) -> int:
    """Expected values are rebuilt from raw quantity and price, not from the registry."""
    if name.startswith("drywall weighted"):
        es = [data.latest(i) for i in data.estimate_ids() if data.latest(i).kind == "hospital"]
        lines = [ln for e in es for ln in e.lines if ln.trade == "drywall"]
        return round(sum(ln.qty * ln.unit_cents for ln in lines) / sum(ln.qty for ln in lines))
    if name == "change in total":
        a = sum(ln.qty * ln.unit_cents for ln in data.version("E2", 1).lines)
        b = sum(ln.qty * ln.unit_cents for ln in data.version("E2", 2).lines)
        return (b + b * 1100 // 10000 + b * 300 // 10000) - (a + a * 1100 // 10000 + a * 300 // 10000)
    if name.startswith("Parkside"):
        d = sum(ln.qty * ln.unit_cents for ln in data.latest("E5").lines)
        return d + d * 1100 // 10000 + d * 300 // 10000
    return want
