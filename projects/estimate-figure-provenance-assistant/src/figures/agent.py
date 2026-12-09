"""Question -> tool plan (model, rules as fallback) -> code-computed figures -> agreement check -> answer."""

import json
import re

from . import appview, data, llm, registry, tools

NAMES = {"riverside": "E1", "northgate": "E2", "harbor": "E3", "cedar": "E4", "parkside": "E5"}
SYSTEM = ("You route questions about construction estimates to one tool. Reply with one line of JSON only: "
          '{"tool": "<name>", "args": {...}}. Tools: unit_cost(trade, kind) trades=' + "/".join(data.TRADES)
          + " kinds=" + "/".join(data.KINDS) + "; estimate_total(estimate); explain_change(estimate); "
          "check_estimate(estimate); propose_update(estimate, trade, pct). Estimates: "
          + ", ".join(f"{k.capitalize()}={v}" for k, v in NAMES.items()) + '. If no tool fits reply {"tool": "none"}.')


def _estimate(q: str) -> str | None:
    for word, eid in NAMES.items():
        if word in q:
            return eid
    return None


def rules_plan(question: str) -> dict:
    q = question.lower()
    if any(w in q for w in tools.NOT_ALLOWED):
        return {"tool": "none", "args": {}}
    eid = _estimate(q)
    trade = next((t for t in data.TRADES if t in q), None) or ("hvac" if "air handling" in q else None)
    if eid and trade and re.search(r"\b(raise|increase|lower|reduce|cut|change|bump)\b", q):
        m = re.search(r"(\d{1,2})\s*(?:%|percent)", q)
        if m:
            pct = int(m.group(1)) * (-1 if re.search(r"\b(lower|reduce|cut)\b", q) else 1)
            return {"tool": "propose_update", "args": {"estimate": eid, "trade": trade, "pct": pct}}
    if eid and re.search(r"\b(why|go up|went up|increase|changed|change|driver)", q):
        return {"tool": "explain_change", "args": {"estimate": eid}}
    if eid and re.search(r"outdated|stale|missing|problem|check|flag", q):
        return {"tool": "check_estimate", "args": {"estimate": eid}}
    if eid and re.search(r"total|how much|price|bid", q):
        return {"tool": "estimate_total", "args": {"estimate": eid}}
    kind = next((k for k in data.KINDS if k in q), None)
    if trade and kind:
        return {"tool": "unit_cost", "args": {"trade": trade, "kind": kind}}
    return {"tool": "none", "args": {}}


def valid(plan: dict) -> bool:
    spec = tools.SPECS.get(plan.get("tool"))
    args = plan.get("args")
    if not spec or not isinstance(args, dict) or set(args) != set(spec["args"]):
        return False
    for k, allowed in spec["args"].items():
        v = args[k]
        if allowed and v not in allowed:
            return False
        if k == "estimate" and v not in data.estimate_ids():
            return False
        if k == "pct" and (not isinstance(v, int) or isinstance(v, bool)):
            return False
    return True


def plan(question: str, use_model: bool, visitor: str = "") -> dict:
    fallback = rules_plan(question)
    if not use_model:
        return {**fallback, "by": "rules", "note": "model switched off"}
    if fallback["tool"] == "none" and any(w in question.lower() for w in tools.NOT_ALLOWED):
        return {**fallback, "by": "rules", "note": "policy words matched before any model call"}
    try:
        rep = llm.chat(SYSTEM, question, max_tokens=60, visitor=visitor)
    except llm.Unavailable as e:
        return {**fallback, "by": "rules", "note": f"model unavailable ({e}); rule router used"}
    m = re.search(r"\{.*\}", rep.text, re.S)
    try:
        got = json.loads(m.group(0)) if m else {}
    except ValueError:
        got = {}
    if got.get("tool") == "none":
        return {"tool": "none", "args": {}, "by": "model", "note": rep.source}
    if valid(got):
        return {"tool": got["tool"], "args": got["args"], "by": "model", "note": rep.source}
    return {**fallback, "by": "rules", "note": f"model plan was not a valid tool call; rule router used ({rep.source})"}


def verify(f: registry.Figure) -> dict:
    known = {ln.id for e in data.ESTIMATES.values() for ln in e.lines}
    out = {"id": f.id, "sources_found": set(f.sources) <= known, "app": None, "agrees": True}
    if f.app_ref:
        app = appview.value_of(f.app_ref)
        out["app"] = app
        out["agrees"] = app == f.value
    return out


NUM = re.compile(r"\$?\d{1,3}(?:,\d{3})+(?:\.\d+)?|\$?\d+\.\d{2}\b|\$\d+|\b\d{4,}\b")


def _cents(tok: str) -> int:
    return round(float(tok.replace("$", "").replace(",", "")) * 100)


def check_summary(text: str, figs: list[registry.Figure]) -> list[str]:
    allowed = {f.value for f in figs} | {abs(f.value) for f in figs}
    return [t for t in NUM.findall(re.sub(r"\d{4}-\d{2}-\d{2}", "", text)) if _cents(t) not in allowed]


def summarize(answer: str, figs: list[registry.Figure], visitor: str = "") -> dict:
    try:
        rep = llm.chat("You write one plain sentence for a construction estimator.",
                       f"Facts: {answer}\nWrite ONE sentence saying what the estimator should look at first. "
                       "Do not introduce any number that is not in the facts.", max_tokens=45, visitor=visitor)
    except llm.Unavailable as e:
        return {"text": "", "by": "none", "note": f"model unavailable ({e})"}
    bad = check_summary(rep.text, figs)
    if bad:
        return {"text": "", "by": "none",
                "note": f"model sentence used figure(s) not in the registry ({', '.join(bad)}); dropped ({rep.source})"}
    return {"text": rep.text.strip(), "by": "model", "note": rep.source}


def ask(question: str, use_model: bool = True, drift: bool = False, visitor: str = "",
        agreement_check: bool = True) -> dict:
    p = plan(question, use_model, visitor)
    res = {"question": question, "plan": p, "status": "ok", "answer": "", "figures": [], "rows": [], "summary": None}
    if p["tool"] == "none":
        res.update(status="refused", answer="No tool covers this. The assistant can read estimates and propose changes; "
                                            "it cannot delete, send or apply anything.")
        return res
    try:
        out = tools.TOOLS[p["tool"]](**p["args"], drift=drift)
    except tools.ToolError as e:
        res.update(status="refused", answer=str(e))
        return res
    figs = out["figures"]
    checks = [verify(f) for f in figs]
    bad = [c for c in checks if not c["agrees"] or not c["sources_found"]]
    shown = {f.id: f.show() for f in figs}
    text = out["template"]
    for fid, s in shown.items():
        text = text.replace("{" + fid + "}", s)
    res["figures"] = [{**tools.figure_dict(f), "check": c} for f, c in zip(figs, checks, strict=True)]
    res["rows"] = [{k: shown.get(v.strip("{}"), v) if isinstance(v, str) and v.startswith("{") else v
                    for k, v in r.items()} for r in out["rows"]]
    if bad and agreement_check:
        f0 = next(f for f in figs if f.id == bad[0]["id"])
        res.update(status="withheld",
                   answer=(f"Withheld. The tool computed {f0.name} as {f0.show()} but the estimate grid shows "
                           f"{data.usd(bad[0]['app'])}. Two definitions of one figure are in play; fix the shared "
                           "definition before this answer reaches an estimator."))
        return res
    res["answer"] = text
    if "proposal" in out:
        res["status"] = "proposal"
        res["proposal"] = out["proposal"]
    if use_model and res["status"] == "ok":
        res["summary"] = summarize(text, figs, visitor)
    return res
