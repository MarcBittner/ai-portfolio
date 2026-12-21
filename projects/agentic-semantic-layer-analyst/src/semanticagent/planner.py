"""Turns a question into one tool call. A rule planner is always available; a model planner (through the
shared gateway) is optional and every plan it returns is validated by the same code before it runs."""
import json
import os
import re
import urllib.request

from . import semantic as sl

REFUSE_WORDS = ("drop", "delete", "update", "insert", "password", "salary", "churn", "customer", "forecast", "predict")
HIGH = ("top", "best", "highest", "most", "biggest", "largest")
LOW = ("lowest", "worst", "least", "smallest", "weakest")
COMPARE = ("compare", " vs ", "versus", "change", "growth", "grew", "vs.")


def _words(q):
    return re.findall(r"[a-z0-9%.]+", q.lower())


def _has(q, phrase):
    return re.search(rf"\b{re.escape(phrase)}\b", q) is not None


def rule_plan(question: str) -> dict:
    q = " " + question.lower() + " "
    for w in REFUSE_WORDS:
        if _has(q, w):
            return {"tool": "refuse", "reason": f"'{w}' is outside the semantic layer. Available metrics: {', '.join(sl.METRICS)}."}
    metric = None
    for m in sl.METRICS.values():
        if any(_has(q, s) for s in sorted(m.synonyms, key=len, reverse=True)):
            metric = m.name
            if m.name == "gross_margin_pct":
                break
    if metric is None:
        return {"tool": "refuse", "reason": f"No metric in the semantic layer matches. Available metrics: {', '.join(sl.METRICS)}."}
    filters: dict[str, list[str]] = {}
    for d in sl.DIMENSIONS.values():
        hits = [v for v in d.values if _has(q, v.lower())]
        if hits:
            filters[d.name] = hits
    by = []
    for m in re.finditer(r"\b(?:by|per|across|each|which|what)\s+([a-z]+)", q):
        for d in sl.DIMENSIONS.values():
            if m.group(1) in d.synonyms and d.name not in by:
                by.append(d.name)
    order = "asc" if any(_has(q, w) for w in LOW) else "desc"
    limit = 1 if any(_has(q, w) for w in HIGH + LOW) else sl.ROW_CAP
    quarters = filters.get("quarter", [])
    if any(c in q for c in COMPARE) and len(quarters) == 2:
        rest = {k: v for k, v in filters.items() if k != "quarter"}
        return {"tool": "compare_periods", "metric": metric, "by": [b for b in by if b != "quarter"] or ["region"],
                "filters": rest, "a": quarters[0], "b": quarters[1]}
    if limit == 1 and not by:
        free = [d for d in ("region", "category", "channel") if d not in filters]
        by = free[:1]
    return {"tool": "query_metric", "metric": metric, "by": by, "filters": filters, "order": order, "limit": limit}


def validate(plan: dict) -> dict:
    """Raises SemanticError if the plan names anything the semantic layer does not define."""
    tool = plan.get("tool")
    if tool == "refuse":
        return {"tool": "refuse", "reason": str(plan.get("reason", "Out of scope."))[:300]}
    if tool not in ("query_metric", "compare_periods"):
        raise sl.SemanticError(f"unknown tool {tool!r}")
    sl.compile_query(plan.get("metric", ""), plan.get("by", []), plan.get("filters", {}), plan.get("order", "desc"), plan.get("limit", sl.ROW_CAP))
    if tool == "compare_periods":
        for k in ("a", "b"):
            if plan.get(k) not in sl.DIMENSIONS["quarter"].values:
                raise sl.SemanticError(f"bad period {plan.get(k)!r}")
    return plan


SYSTEM = (
    "You plan one analytics tool call. Reply with JSON only. Tools: "
    '{"tool":"query_metric","metric":M,"by":[D],"filters":{D:[V]},"order":"desc|asc","limit":N} or '
    '{"tool":"compare_periods","metric":M,"by":[D],"filters":{D:[V]},"a":"Q2","b":"Q3"} or '
    '{"tool":"refuse","reason":"..."} when the question needs something not listed. '
    "Use only these names. "
)


def model_plan(question: str, visitor: str = ""):
    url = os.environ.get("LLM_GATEWAY_URL")
    if not url:
        return None, "offline"
    cat = sl.catalog()
    prompt = (
        "Metrics: " + ", ".join(m["name"] for m in cat["metrics"]) + ". Dimensions: "
        + "; ".join(f"{d['name']}={'/'.join(d['values'])}" for d in cat["dimensions"]) + f".\nQuestion: {question}\nJSON:"
    )
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"]
        tier = d.get("x_tier", "?")
        m = re.search(r"\{.*\}", text, re.DOTALL)
        return (json.loads(m.group(0)) if m else None), tier
    except (OSError, ValueError, KeyError, IndexError):
        return None, "unreachable"
