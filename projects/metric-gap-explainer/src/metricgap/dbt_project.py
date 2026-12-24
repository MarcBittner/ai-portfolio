"""Writes the settled definition as a dbt project and runs its tests here in DuckDB."""

from __future__ import annotations

import re

import yaml

from . import sqlmodel
from .sqlmodel import Query

NAME = "gold_benefit_use"
VARS = {"month_start": "2026-03-01", "month_end": "2026-03-31"}


def build(desk, q: Query, answers: dict[str, str]) -> dict:
    parts = _split(q)
    member, plan = _member_sql(q, parts), _plan_sql(parts)
    return {"files": [{"path": p, "text": t} for p, t in _files(desk, q, answers, parts, member, plan).items()],
            "tests": _run_tests(desk, q, parts, member, plan)}


def _split(q: Query) -> dict:
    """The value as sums over members: (spend.spent, funded.funded) and the formula around them."""
    sums = list(dict.fromkeys(re.findall(r"sum\((\w+)\.(\w+)\)", q.main.select["value"])))
    formula = re.sub(r"sum\(\w+\.(\w+)\)", r"sum(\1)", q.main.select["value"])
    return {"sums": sums, "formula": formula}


def _member_sql(q: Query, parts: dict, source=lambda t: f"silver.{t}") -> str:
    rows = q.clone()
    rows.main.select = {"member_id": f"{q.main.base}.member_id", "plan_id": q.main.select["plan_id"],
                        **{c: f"coalesce({r}.{c}, 0)" for r, c in parts["sums"]}}
    rows.main.group = ()
    return sqlmodel.render(rows, source)


def _plan_sql(parts: dict, relation: str = "member") -> str:
    sums = ", ".join(f"sum({c}) AS {c}" for _, c in parts["sums"])
    return f"SELECT plan_id, count(*) AS members, {sums}, {parts['formula']} AS benefit_use_pct\nFROM {relation}\nGROUP BY plan_id"


def _by_purchase_day(q: Query) -> bool:
    """A purchase of late February can post in March, so by posting day a member may pass the month's allowance."""
    return not any("posted_on" in c for node in q.ctes.values() for c in node.where.get("period", ()))


def _run_tests(desk, q: Query, parts: dict, member: str, plan: str) -> list[dict]:
    spent, funded = (c for _, c in parts["sums"])
    expected = desk.engine.measure(q).plans
    both = f"WITH member AS ({member}), plan AS ({plan})"
    checks = [
        ("unique: member_id", f"{both} SELECT count(*) FROM (SELECT member_id FROM member GROUP BY 1 HAVING count(*) > 1)"),
        ("not_null: plan_id", f"{both} SELECT count(*) FROM member WHERE plan_id IS NULL"),
        ("relationships: plan_id", f"{both} SELECT count(*) FROM member WHERE plan_id NOT IN (SELECT plan_id FROM silver.plans)"),
        ("spent_within_funded", f"{both} SELECT count(*) FROM member WHERE {spent} > {funded} + 0.005"),
        ("matches_settled_numbers", f"{both} SELECT count(*) FROM plan LEFT JOIN {_expected(expected)} USING (plan_id) "
                                    "WHERE expected IS NULL OR abs(benefit_use_pct - expected) > 0.0001"),
    ]
    if not _by_purchase_day(q):
        checks = [c for c in checks if c[0] != "spent_within_funded"]
    out = []
    for name, sql in checks:
        bad = desk.engine.rows(sql)[0][0]
        out.append({"name": name, "ok": bad == 0, "failures": bad})
    return out


def _expected(values: dict[str, float]) -> str:
    return "(VALUES " + ", ".join(f"('{p}', {v:.6f})" for p, v in values.items()) + ") AS e(plan_id, expected)"


def _dbt(sql: str) -> str:
    for name, day in VARS.items():
        sql = sql.replace(f"CAST('{day}' AS DATE)", f"CAST('{{{{ var(\"{name}\") }}}}' AS DATE)")
    return sql


def _yaml(data: dict) -> str:
    return yaml.safe_dump(data, sort_keys=False, width=110, allow_unicode=True)


def _files(desk, q, answers, parts, member, plan) -> dict[str, str]:
    spent, funded = (c for _, c in parts["sums"])
    decisions = [f"{desk.questions[k]['ask']} {desk.questions[k]['answers'][a]}." for k, a in answers.items()]
    meaning = f"{desk.catalog['metric']}: {desk.catalog['meaning']}. " + " ".join(decisions)
    model = _dbt(_member_sql(q, parts, lambda t: f"{{{{ source('silver', '{t}') }}}}"))
    schema = {
        "version": 2,
        "models": [
            {"name": f"{NAME}_member", "description": "One row per member with an allowance in the month. " + meaning,
             "config": {"contract": {"enforced": True}},
             "columns": [
                 {"name": "member_id", "data_type": "integer", "data_tests": ["unique", "not_null"]},
                 {"name": "plan_id", "data_type": "string", "data_tests": ["not_null", {"relationships": {"arguments": {
                     "to": "source('silver', 'plans')", "field": "plan_id"}}}]},
                 {"name": spent, "data_type": "double"}, {"name": funded, "data_type": "double"},
                 {"name": "benefit_month", "data_type": "date"}]},
            {"name": f"{NAME}_plan", "description": "One row per health plan. " + meaning,
             "columns": [{"name": "plan_id", "data_tests": ["unique", "not_null"]}, {"name": "benefit_use_pct", "data_tests": ["not_null"]}]},
            {"name": "time_spine", "description": "One row per day, which the semantic layer needs.",
             "time_spine": {"standard_granularity_column": "date_day"}, "columns": [{"name": "date_day", "granularity": "day"}]},
        ]}
    semantic = {
        "semantic_models": [{
            "name": "benefit_use_member", "model": f"ref('{NAME}_member')", "defaults": {"agg_time_dimension": "benefit_month"},
            "entities": [{"name": "member", "type": "primary", "expr": "member_id"}, {"name": "plan", "type": "foreign", "expr": "plan_id"}],
            "dimensions": [{"name": "benefit_month", "type": "time", "type_params": {"time_granularity": "month"}},
                           {"name": "health_plan", "type": "categorical", "expr": "plan_id"}],
            "measures": [{"name": f"{c}_dollars", "agg": "sum", "expr": c} for c in (spent, funded)]}],
        "metrics": [
            *({"name": f"{c}_total", "label": f"Dollars {c}", "type": "simple", "type_params": {"measure": f"{c}_dollars"}} for c in (spent, funded)),
            {"name": "benefit_use", "label": desk.catalog["metric"], "description": meaning, "type": "ratio",
             "type_params": {"numerator": f"{spent}_total", "denominator": f"{funded}_total"}}]}
    exposures = {"version": 2, "exposures": [
        {"name": r, "label": d["name"], "type": "dashboard", "description": f"Read by: {d['readers']}.",
         "owner": {"name": "analytics engineering", "email": "owner@example.com"}, "depends_on": [f"ref('{NAME}_plan')"]}
        for r, d in desk.catalog["reports"].items()]}
    metric_view = {
        "version": "1.1", "source": f"gold.{NAME}_member", "comment": meaning,
        "dimensions": [{"name": "health_plan", "expr": "plan_id"}, {"name": "benefit_month", "expr": "benefit_month"}],
        "measures": [{"name": "benefit_use", "expr": f"SUM({spent}) / SUM({funded})"}]}
    return {
        f"models/gold/{NAME}_member.sql": "{{ config(materialized='table') }}\n\nSELECT *, CAST('{{ var(\"month_start\") }}' AS DATE) AS benefit_month\nFROM (\n"
                                          + model + "\n) AS members\n",
        f"models/gold/{NAME}_plan.sql": "{{ config(materialized='table') }}\n\n" + _plan_sql(parts, f"{{{{ ref('{NAME}_member') }}}}") + "\n",
        "models/gold/_gold.yml": _yaml(schema),
        "models/semantic/_benefit_use.yml": _yaml(semantic),
        "models/semantic/time_spine.sql": "{{ config(materialized='table') }}\n\nSELECT CAST(date_day AS DATE) AS date_day\nFROM (\n"
                                          "{{ dbt.date_spine('day', \"CAST('2026-01-01' AS DATE)\", \"CAST('2027-01-01' AS DATE)\") }}\n) AS days\n",
        "models/_exposures.yml": _yaml(exposures),
        "models/_sources.yml": _yaml({"version": 2, "sources": [{"name": "silver", "schema": "silver", "tables": [
            {"name": t} for t in desk.engine.schema]}]}),
        **({"tests/spent_within_funded.sql": f"SELECT * FROM {{{{ ref('{NAME}_member') }}}} WHERE {spent} > {funded} + 0.005\n"}
           if _by_purchase_day(q) else {}),
        "tests/matches_settled_numbers.sql": "-- Compares with the numbers the reports were settled on. Holds for the settled month only.\n"
            f"{{{{ config(enabled=var('month_start') == '{VARS['month_start']}') }}}}\n"
            f"SELECT p.plan_id FROM {{{{ ref('{NAME}_plan') }}}} AS p\nLEFT JOIN {_expected(desk.engine.measure(q).plans)} ON e.plan_id = p.plan_id\n"
            "WHERE e.expected IS NULL OR abs(p.benefit_use_pct - e.expected) > 0.0001\n",
        "databricks/benefit_use_metric_view.sql": "-- For Unity Catalog. This demo has no Databricks, so this file was not run.\n"
            "CREATE OR REPLACE VIEW gold.benefit_use\nWITH METRICS\nLANGUAGE YAML\nAS $$\n" + _yaml(metric_view) + "$$;\n",
        "definition.sql": sqlmodel.render(q) + "\n",
        "dbt_project.yml": _yaml({"name": "benefit_use", "version": "1.0.0", "config-version": 2, "profile": "benefit_use",
                                  "model-paths": ["models"], "test-paths": ["tests"], "vars": VARS}),
        "profiles.yml": _yaml({"benefit_use": {"target": "dev", "outputs": {"dev": {
            "type": "duckdb", "path": "warehouse.duckdb", "schema": "gold", "threads": 1}}}}),
    }
