"""The delivery, six test tables and eight data products as a Dagster asset graph, run afresh at each press.

A failed check with `blocking=True` and severity ERROR stops everything below it, so what waits is whatever
Dagster did not build.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache

import dagster as dg
import duckdb

from . import files, rules, units
from .generator import Delivery

POLICIES = {
    "whole": "Hold the whole delivery",
    "failed": "Hold only the tests that failed or could not be decided",
    "warn": "Hold nothing, pass it on with a warning",
}
_LOCK = threading.Lock()  # one graph at a time keeps memory flat


@dataclass
class Run:
    findings: dict[str, rules.Finding]
    loaded: set[str]
    waiting: set[str]
    warned: set[str]
    checks_run: dict[str, tuple[int, int]]
    rows_loaded: dict[str, int]


def move(planned: date, days_to_spare: int, wait: int) -> date:
    """The date slips only by the working days of waiting that the days to spare cannot absorb."""
    slip = max(0, wait - days_to_spare)
    while slip:
        planned += timedelta(days=1)
        if planned.weekday() < 5:
            slip -= 1
    return planned


def upstream_tests(product: str) -> set[str]:
    products = files.products()
    out: set[str] = set()
    for name in products[product].inputs:
        out |= upstream_tests(name) if name in products else {name}
    return out


def _key(name: str) -> str:
    return name.replace("-", "_")


def _execute(judge_feed, policy: str, rows_of) -> tuple[dict, set[str], dict, dict]:
    contracts, products = files.contracts(), files.products()
    findings: dict[str, rules.Finding] = {}
    rows_loaded: dict[str, int] = {}
    db = duckdb.connect(config={"memory_limit": "48MB", "threads": 1})
    assets, checks = [], []

    def checked(test):
        @dg.asset(name=f"checked_{_key(test)}", deps=["delivery"])
        def _asset():
            findings[test] = judge_feed(test)

        return _asset

    def check(test, name):
        severity = contracts[test].severity[name]
        level = dg.AssetCheckSeverity.WARN if policy == "warn" or severity != "error" else dg.AssetCheckSeverity.ERROR

        @dg.asset_check(asset=f"checked_{_key(test)}", name=_key(name), blocking=True)
        def _check():
            passed, detail = findings[test].checks[name]
            return dg.AssetCheckResult(passed=passed, severity=level, description=detail)

        return _check

    def table(test):
        deps = [f"checked_{_key(test)}"] + (["whole_delivery"] if policy == "whole" else [])

        @dg.asset(name=f"table_{_key(test)}", deps=deps)
        def _asset():
            db.execute(f"create table t_{_key(test)} (compound text, molar double)")
            rows = rows_of(test)
            if rows:
                db.executemany(f"insert into t_{_key(test)} values (?, ?)", rows)
            rows_loaded[test] = len(rows)

        return _asset

    def product(spec):
        sources = [f"product_{_key(i)}" if i in products else f"table_{_key(i)}" for i in spec.inputs]

        @dg.asset(name=f"product_{_key(spec.id)}", deps=sources)
        def _asset():
            tables = [s.replace("product_", "p_").replace("table_", "t_") for s in sources]
            union = " union all ".join(f"select compound, molar from {t}" for t in tables)
            db.execute(f"create table p_{_key(spec.id)} as select compound, min(molar) molar "
                       f"from ({union}) group by compound")

        return _asset

    @dg.asset(name="delivery")
    def delivery_asset():
        pass

    assets.append(delivery_asset)
    for test in contracts:
        assets += [checked(test), table(test)]
        checks += [check(test, name) for name in contracts[test].checks]
    if policy == "whole":
        @dg.asset(name="whole_delivery", deps=[f"checked_{_key(t)}" for t in contracts])
        def gate():
            pass

        assets.append(gate)
    assets += [product(spec) for spec in products.values()]

    with _LOCK, dg.DagsterInstance.ephemeral() as instance:
        result = dg.materialize(
            [*assets, *checks], instance=instance, raise_on_error=False,
            run_config={"loggers": {"console": {"config": {"log_level": "CRITICAL"}}}},
        )
    db.close()
    built = {e.asset_key.to_user_string() for e in result.get_asset_materialization_events()}
    evaluations = {
        (e.asset_key.to_user_string(), e.check_name): e.passed for e in result.get_asset_check_evaluations()
    }
    return findings, built, evaluations, rows_loaded


def run(delivery: Delivery, policy: str, limits: rules.Limits) -> Run:
    contracts, products = files.contracts(), files.products()

    def judge_feed(test):
        return rules.judge(delivery.feeds[test], contracts[test], limits)

    def rows_of(test):
        # Values reach a table only as the file states them; a unit we cannot read gives no number.
        out = []
        for row in delivery.feeds[test].rows:
            code = units.ucum(row.unit)
            if not row.control and code and units.is_amount(code):
                out.append((row.compound, units.to_molar(row.value, code)))
        return out

    findings, built, evaluations, rows_loaded = _execute(judge_feed, policy, rows_of)
    loaded = {t for t in contracts if f"table_{_key(t)}" in built}
    waiting_ = {p for p in products if f"product_{_key(p)}" not in built}
    bad = {t for t, f in findings.items() if f.verdict != "use"}
    warned = {p for p in products if p not in waiting_ and upstream_tests(p) & bad}
    checks_run = {}
    for pid in products:
        mine = [ok for (asset, _), ok in evaluations.items()
                if asset.removeprefix("checked_").replace("_", "-") in upstream_tests(pid)]
        checks_run[pid] = (sum(mine), len(mine))
    in_order = {t: findings[t] for t in contracts}  # Dagster runs them in its own order
    return Run(in_order, loaded, waiting_, warned, checks_run, rows_loaded)


@cache
def waiting(held: frozenset[str], policy: str) -> frozenset[str]:
    """Which products Dagster leaves unbuilt when these tests fail their checks."""
    contracts = files.contracts()

    def judged(test):
        ok = test not in held
        return rules.Finding(test, "use" if ok else "stop", "", "", {n: (ok, "") for n in contracts[test].checks})

    _, built, _, _ = _execute(judged, policy, lambda test: [])
    return frozenset(p for p in files.products() if f"product_{_key(p)}" not in built)
