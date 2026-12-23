"""Plain-language questions over governed metrics.

A planner (built-in rules, or a language model) only names a metric, a grouping and filters from the catalog.
This module checks the plan and writes the SQL, so neither planner can invent a column or a definition.
"""

import json
import os
import re
import urllib.request

METRICS = {
    "arr": ("sum(arr)", "ARR: yearly value of active subscriptions", ["arr", "annual recurring revenue"]),
    "open_pipeline": ("sum(open_pipeline)", "Open pipeline: open opportunity value for prospects",
                      ["pipeline"]),
    "customers": ("count(*) FILTER (stage = 'Customer')", "Customers: accounts with stage Customer",
                  ["how many customers", "customer count", "number of customers"]),
    "adoption": ("round(avg(adoption), 2)", "Adoption: active agents over paid seats, last 4 weeks",
                 ["adoption"]),
    "at_risk_arr": ("sum(arr) FILTER (health = 'At risk')",
                    "ARR at risk: ARR of accounts with adoption under 50% or active agents down 15% or more",
                    ["arr at risk", "at risk arr", "revenue at risk"]),
}
DIMENSIONS = ["region", "segment", "partner", "industry", "health", "account"]
FILTERS = {"region": ["East", "Central", "West"], "segment": ["Enterprise", "Mid-market"],
           "health": ["At risk", "Healthy", "Expansion ready"],
           "partner": ["Direct", "Northline Partners", "Summit Resellers"]}


class Refusal(Exception):
    pass


def rules_plan(question: str) -> dict:
    q = " " + re.sub(r"[^a-z0-9 -]", " ", question.lower()) + " "
    if re.search(r"\b(forecast|predict|next (quarter|year)|churn rate|nps|margin|bookings)\b", q):
        raise Refusal("That is not a governed metric yet, so there is no trusted number to give.")
    hits = [(len(word), key) for key, (_, _, words) in METRICS.items() for word in words if f" {word} " in q]
    if not hits:
        if re.search(r"\b(revenue|sales)\b", q):
            raise Refusal("'Revenue' could mean ARR or open pipeline. Ask for one of them.")
        raise Refusal("I could not tie that to a governed metric. Try ARR, pipeline, customers or adoption.")
    best = max(hits)
    plan = {"metric": best[1], "group_by": None, "filters": {}}
    by = re.search(r"\b(?:by|per|for each) ([a-z]+)", q)
    if by:
        word = by.group(1).rstrip("s")
        if word not in DIMENSIONS:
            raise Refusal(f"There is no governed grouping called '{by.group(1)}'.")
        plan["group_by"] = word
    for column, values in FILTERS.items():
        for value in values:
            if f" {value.lower()} " in q:
                plan["filters"][column] = value
    place = re.search(r" in (?:the )?([a-z]+)", q)
    if place and place.group(1) not in [v.lower() for vs in FILTERS.values() for v in vs]:
        raise Refusal(f"'{place.group(1)}' is not a value the model knows, so the filter would be ignored.")
    return plan


def model_plan(question: str) -> dict:
    catalog = {"metrics": {k: v[1] for k, v in METRICS.items()}, "group_by": DIMENSIONS, "filters": FILTERS}
    body = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0, "messages": [
        {"role": "system", "content": "Turn the question into JSON {\"metric\",\"group_by\",\"filters\"} using only "
         "names from this catalog. If it cannot be answered exactly, return {\"refuse\": reason}. "
         + json.dumps(catalog)},
        {"role": "user", "content": question}]}
    request = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/chat/completions",
                                     json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=15) as reply:
        text = json.load(reply)["choices"][0]["message"]["content"]
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


def compile_sql(plan: dict) -> tuple[str, list]:
    if plan.get("refuse"):
        raise Refusal(str(plan["refuse"]))
    metric, group, filters = plan.get("metric"), plan.get("group_by"), plan.get("filters") or {}
    if metric not in METRICS or (group and group not in DIMENSIONS):
        raise Refusal("The plan named something that is not in the catalog.")
    if any(value not in FILTERS.get(column, []) for column, value in filters.items()):
        raise Refusal("The plan used a filter value that is not in the catalog.")
    select = f"{group}, " if group else ""
    sql = f"SELECT {select}coalesce({METRICS[metric][0]}, 0) AS {metric} FROM account_360"
    if filters:
        sql += " WHERE " + " AND ".join(f"{column} = ?" for column in filters)
    if group:
        sql += f" GROUP BY {group} ORDER BY {metric} DESC, {group}"
    return sql, list(filters.values())


def answer(warehouse, question: str) -> dict:
    planner = "built-in rules"
    try:
        plan = None
        if os.environ.get("LLM_GATEWAY_URL"):
            try:
                plan, planner = model_plan(question), "language model"
            except (OSError, ValueError, KeyError):
                planner = "built-in rules (model unavailable)"
        sql, args = compile_sql(plan if plan is not None else rules_plan(question))
    except Refusal as why:
        return {"answered": False, "reason": str(why), "planner": planner}
    metric = next(key for key in METRICS if f" AS {key} " in sql)
    return {"answered": True, "planner": planner, "definition": METRICS[metric][1], "sql": sql, "values": args,
            "rows": warehouse.rows(sql, args)}


# Each case: the question, then hand-written SQL for the right answer, or None when it must refuse.
TESTS = [
    ("What is ARR by region?",
     "SELECT region, sum(arr) FROM crm_accounts JOIN subscriptions USING (crm_id) GROUP BY 1"),
    ("ARR in the West",
     "SELECT sum(arr) FROM crm_accounts JOIN subscriptions USING (crm_id) WHERE region = 'West'"),
    ("Open pipeline by segment", "SELECT segment, sum(open_pipeline) FROM crm_accounts GROUP BY 1"),
    ("How many customers do we have by partner?",
     "SELECT partner, count(*) FROM crm_accounts WHERE stage = 'Customer' GROUP BY 1"),
    ("How much revenue at risk is there in Central?",
     ("SELECT sum(a.arr) FROM account_360 a JOIN product_signals p USING (crm_id) "
      "WHERE p.health = 'At risk' AND a.region = 'Central'")),
    ("What was revenue by region?", None),
    ("Forecast ARR next quarter", None),
    ("ARR by sales rep", None),
    ("ARR in Europe", None),
]


def run_tests(warehouse) -> dict:
    results = []
    for question, truth in TESTS:
        got = answer(warehouse, question)
        if truth is None:
            verdict = "wrong answer" if got["answered"] else "correctly refused"
        elif not got["answered"]:
            verdict = "refused, should answer"
        else:
            expected = sorted(map(str, warehouse.db.execute(truth).fetchall()))
            verdict = "correct" if sorted(str(tuple(r.values())) for r in got["rows"]) == expected else "wrong answer"
        results.append({"question": question, "verdict": verdict})
    verdicts = [r["verdict"] for r in results]
    return {"results": results, "correct": verdicts.count("correct"), "refused": verdicts.count("correctly refused"),
            "wrong": verdicts.count("wrong answer"), "total": len(results)}
