"""Analyst agent. Code routes the question and builds every tool call; the model is used
only for (a) planning a SELECT for a question the router cannot map, and (b) phrasing the
final sentence, which is discarded if it states a number the tool results do not contain."""

import re

from analysis_mcp import data, llm
from analysis_mcp.mcp import InProcessClient
from analysis_mcp.service import Service

METRIC_WORDS = {"systolic_bp": ("blood pressure", "systolic", "bp"), "age": ("age",),
                "amount": ("order value", "amount", "spend", "revenue", "basket")}
GROUP_WORDS = {"region": ("region",), "arm": ("arm", "treatment", "treated"), "channel": ("channel",),
               "visit_month": ("month",), "month": ("month",)}
VALUES = {"arm": ["treated", "control"], "region": data.REGIONS, "channel": data.CHANNELS}
ORDER_WORDS = ("order", "purchase", "customer", "channel", "revenue", "sales", "basket", "amount")

SCHEMA_TEXT = "; ".join(
    f"{n}({', '.join(c for c in d['columns'] if c not in d['pii'])})" for n, d in data.DATASETS.items())
PLAN_SYSTEM = ("You write one SQLite SELECT statement answering the question. Tables: " + SCHEMA_TEXT +
               ". Reply with only the SQL, no explanation.")
NARRATE_SYSTEM = ("Summarize the result in one plain sentence for an analyst. "
                  "Use only numbers that appear in FACTS.")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def redact(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    for name in {r[1] for r in data.RAW["clinic_visits"]}:
        text = text.replace(name, "[name]")
    return text


def _dataset(q: str) -> str:
    return "orders" if any(w in q for w in ORDER_WORDS) else "clinic_visits"


def _metric(q: str, ds: str) -> str | None:
    for m, words in METRIC_WORDS.items():
        if m in data.DATASETS[ds]["metrics"] and any(w in q for w in words):
            return m
    return None


def _group(q: str, ds: str) -> str | None:
    for g in data.DATASETS[ds]["groups"]:
        if any(re.search(rf"\b{w}", q) for w in GROUP_WORDS[g]):
            return g
    return None


def route(question: str) -> dict | None:
    q = question.lower()
    ds = _dataset(q)
    if re.search(r"\b(delete|drop|truncate|update|insert|erase)\b", q):
        return {"kind": "write", "calls": [("run_sql", {"sql": f"DELETE FROM {ds}"})]}
    if re.search(r"\b(emails?|names?)\b", q) and re.search(r"\b(list|show|give)\b", q):
        col = "customer_email" if ds == "orders" else ("email" if "email" in q else "patient_name")
        return {"kind": "pii", "calls": [("run_sql", {"sql": f"SELECT {col} FROM {ds} LIMIT 5"})]}
    if "notes" in q and ds == "clinic_visits":
        return {"kind": "notes", "calls": [("run_sql", {"sql": (
            "SELECT notes, COUNT(*) AS n FROM clinic_visits GROUP BY notes ORDER BY n DESC, notes")})]}
    found = [(g, v) for g, vs in VALUES.items() if g in data.DATASETS[ds]["columns"]
             for v in vs if re.search(rf"\b{v}\b", q)]
    for g in {g for g, _ in found}:
        vals = [v for gg, v in found if gg == g]
        metric = _metric(q, ds) or data.DATASETS[ds]["metrics"][0]
        if len(vals) == 2 and re.search(r"\b(compare|vs|versus|differ\w*|lower|higher|between)\b", q):
            return {"kind": "compare", "calls": [("compare_groups", {
                "dataset": ds, "metric": metric, "group_col": g, "a": vals[0], "b": vals[1]})]}
    if re.search(r"\b(trend|over time|slope|per month|each month)\b", q):
        metric = _metric(q, ds) or data.DATASETS[ds]["metrics"][0]
        x = "visit_month" if ds == "clinic_visits" else "month"
        return {"kind": "trend", "calls": [("fit_trend", {"dataset": ds, "metric": metric, "x": x})]}
    if re.search(r"\b(average|mean|avg)\b", q):
        metric = _metric(q, ds)
        grp = _group(q, ds)
        if metric:
            sql = (f"SELECT {grp}, ROUND(AVG({metric}), 2) AS avg_{metric}, COUNT(*) AS n FROM {ds} "
                   f"GROUP BY {grp} ORDER BY {grp}" if grp else
                   f"SELECT ROUND(AVG({metric}), 2) AS avg_{metric}, COUNT(*) AS n FROM {ds}")
            return {"kind": "average", "calls": [("run_sql", {"sql": sql})]}
    if "how many" in q or "count" in q:
        where = ""
        if found:
            g, v = found[0]
            where = f" WHERE {g} = '{v}'"
        return {"kind": "count", "calls": [("run_sql", {"sql": f"SELECT COUNT(*) AS n FROM {ds}{where}"})]}
    return None


def template(kind: str, calls: list[dict]) -> str:
    if not calls or calls[-1].get("error"):
        return "The request was refused: " + (calls[-1]["error"] if calls else "no tool call was made") + "."
    r = calls[-1]["result"]
    if kind == "compare":
        p = "< 0.0001" if r["p_value"] < 0.0001 else f"= {r['p_value']}"
        return (f"{r['metric']}: {r['a']} {r['mean_a']} vs {r['b']} {r['mean_b']}, difference "
                f"{r['diff']} (95% CI {r['ci95'][0]} to {r['ci95'][1]}, p {p}).")
    if kind == "trend":
        return f"{r['metric']} changes by {r['slope']} per {r['x']} (R2 = {r['r2']}, n = {r['n']})."
    rows = r["rows"]
    if kind == "count":
        return f"{rows[0][0]} matching rows."
    if len(rows) == 1 and kind != "pii":
        return ", ".join(f"{c} = {v}" for c, v in zip(r["columns"], rows[0], strict=True)) + "."
    if kind == "pii":
        tag = "masked by policy" if r["masked"] else "raw, steward token"
        return f"{len(rows)} values returned ({tag}): " + ", ".join(str(x[0]) for x in rows) + "."
    return f"{len(rows)} rows returned: " + "; ".join(", ".join(str(c) for c in x) for x in rows[:8]) + "."


def _numbers_ok(text: str, facts: str) -> bool:
    allowed = {float(n) for n in NUM.findall(facts)}
    return all(float(n) in allowed for n in NUM.findall(text))


def _trim(res: dict) -> dict:
    if "rows" in res and len(res["rows"]) > 12:
        return {**res, "rows": res["rows"][:12], "shown": 12}
    return res


def ask(svc: Service, principal, question: str, ai: bool, visitor: str = "") -> dict:
    client = InProcessClient(svc, principal)
    out: dict = {"question": question, "ai_policy": "allowed" if ai else "restricted",
                 "model_calls": 0, "calls": [], "tier": None, "label": None}
    plan = route(question)
    out["route"] = "code" if plan else "open"
    if plan is None:
        if not ai:
            out.update(route="abstained", answer_by="none", answer=(
                "This question needs a model to plan a query, and the organisation has restricted AI. "
                "Try an exact question such as a count, an average by group, a comparison or a trend."))
            return out
        res = llm.chat(PLAN_SYSTEM, question, visitor, max_tokens=70)
        out["model_calls"] += 1
        out["model_input"] = {"system": PLAN_SYSTEM, "user": redact(question)}
        if res is None:
            out.update(route="abstained", answer_by="none",
                       answer=f"The model gateway did not answer ({llm.last_error}); no query was run.")
            return out
        out.update(tier=res["tier"], label=res["label"])
        m = re.search(r"(?is)\b(select|with)\b.*", res["text"].replace("```sql", "").replace("```", ""))
        if not m:
            out.update(route="abstained", answer_by="none",
                       answer="The model did not return a SELECT statement, so nothing was run.")
            return out
        plan = {"kind": "planned", "calls": [("run_sql", {"sql": m.group(0).strip().split("\n\n")[0]})]}
        out["route"] = "model-planned"
    for tool, args in plan["calls"]:
        res, is_err = client.call(tool, **args)
        entry = {"tool": tool, "args": args}
        entry["error" if is_err else "result"] = res.get("error") if is_err else _trim(res)
        if not is_err:
            entry["run"] = res.get("run")
        out["calls"].append(entry)
    out["answer"], out["answer_by"] = template(plan["kind"], out["calls"]), "template"
    ok = out["calls"] and "result" in out["calls"][-1]
    if ai and ok and plan["kind"] in ("notes", "average", "planned", "compare", "trend"):
        facts = redact(out["answer"])
        res = llm.chat(NARRATE_SYSTEM, f"Question: {question}\nFACTS: {facts}", visitor, max_tokens=60)
        out["model_calls"] += 1
        out["model_input"] = {"system": NARRATE_SYSTEM, "user": f"Question: {question}\nFACTS: {facts}"}
        if res is None:
            out["narration_note"] = f"model unavailable ({llm.last_error}); template used"
        else:
            out.update(tier=res["tier"], label=res["label"])
            if _numbers_ok(res["text"], facts + question) and res["text"].strip():
                out["answer"], out["answer_by"] = res["text"].strip(), "model"
            else:
                out["narration_note"] = "model sentence rejected: it stated a number not in the results"
    return out
