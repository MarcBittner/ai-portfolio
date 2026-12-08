"""Turns per-customer one-off workflows into one core plus small per-customer settings.

Rule: a tool becomes core only when at least two customers use it. A tool used by one customer stays a customer
extension anchored after the step it followed; promoting it later is one line. Parameters equal to the tool's
declared default are not stored as settings.
"""

from .runner import advance, new_run, signature
from .tools import TOOLS, validate_workflow

MIN_CUSTOMERS = 2


def generalize(flows: dict[str, list[dict]]) -> dict:
    uses: dict[str, list[str]] = {}
    for cust, steps in flows.items():
        for s in steps:
            uses.setdefault(s["tool"], []).append(cust)
    core_tools = {t for t, who in uses.items() if len(who) >= MIN_CUSTOMERS}
    longest = max(flows.values(), key=len)
    order = [s["tool"] for s in longest if s["tool"] in core_tools]
    order += [t for t in uses if t in core_tools and t not in order]
    settings: dict[str, dict] = {}
    extensions: dict[str, list[dict]] = {}
    for cust, steps in flows.items():
        cs, ext, prev = {}, [], None
        for s in steps:
            t = s["tool"]
            if t in core_tools:
                over = {k: v for k, v in s.get("params", {}).items() if v != TOOLS[t].params[k].default}
                if over:
                    cs[t] = over
                prev = t
            else:
                ext.append({"tool": t, "after": prev, "params": s.get("params", {})})
                prev = t
        settings[cust], extensions[cust] = cs, ext
    return {"core": order, "settings": settings, "extensions": extensions,
            "tool_usage": {t: sorted(w) for t, w in uses.items()}}


def resolve(g: dict, cust: str) -> list[dict]:
    steps = []
    ext = list(g["extensions"][cust])
    for t in g["core"]:
        step: dict = {"tool": t}
        if t in g["settings"][cust]:
            step["params"] = dict(g["settings"][cust][t])
        steps.append(step)
        steps += [{"tool": e["tool"], **({"params": e["params"]} if e["params"] else {})} for e in ext if e["after"] == t]
    return steps


def uses_core(g: dict, cust: str, tool: str) -> bool:
    return tool in g["core"] and any(s["tool"] == tool for s in resolve(g, cust))


def normalize(steps: list[dict]) -> list[dict]:
    return [{"tool": s["tool"], "params": {k: v for k, v in s.get("params", {}).items()
                                           if v != TOOLS[s["tool"]].params[k].default}} for s in steps]


def roundtrip(flows: dict[str, list[dict]], claims: dict[str, dict]) -> dict:
    g = generalize(flows)
    mismatches, runs = [], 0
    for cust, one_off in flows.items():
        resolved = resolve(g, cust)
        if normalize(resolved) != normalize(one_off) or validate_workflow(resolved):
            mismatches.append({"customer": cust, "problem": "resolved steps differ from the one-off workflow"})
        for c in claims.values():
            runs += 1
            a = advance(new_run("a", c, one_off, {}, "", False))
            b = advance(new_run("b", c, resolved, {}, "", False))
            if signature(a) != signature(b):
                mismatches.append({"customer": cust, "claim": c["id"], "problem": "different outcome"})
    return {"runs": runs, "mismatches": mismatches}
