"""Asks MetricFlow for the SQL of every question under each version of the file, and saves what it prints.

Runs while building only, with the packages in requirements-build.txt:  python scripts/compile_sql.py
"""

import calendar
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loangate import asks


def wanted() -> dict:
    catalog = json.loads((ROOT / "src" / "loangate" / "catalog.json").read_text())
    questions = yaml.safe_load((ROOT / "golden" / "questions.yaml").read_text())
    picks = json.loads((ROOT / "src" / "loangate" / "picks" / "picks.json").read_text())["picks"]
    figures = [q["ask"] for q in questions if q["ask"]] + [p for p in picks.values() if p["tool"] != "none"]
    out = [asks.figure_ask(a) for a in figures]
    months = [f"2026-{m:02d}" for m in range(1, 13)]
    out += [asks.rows_ask(c, m) for c in [None, *catalog["counties"]] for m in months]
    out += [a for m in months for a in asks.parts_asks(m)]
    return {asks.key(a): a for a in out}


def span(period: str) -> tuple[datetime, datetime]:
    year, _, month = period.partition("-")
    first, last = int(month or 1), int(month or 12)
    return datetime(int(year), first, 1), datetime(int(year), last, calendar.monthrange(int(year), last)[1])


def filters(ask: dict) -> list[str]:
    out = []
    if ask["county"]:
        out.append("{{{{ Dimension('loan__county') }}}} = '{}'".format(ask["county"]))
    if ask["branch"]:
        out.append("{{{{ Dimension('loan_month__branch') }}}} = '{}'".format(ask["branch"]))
    return out


def command(ask: dict) -> str:
    start, end = span(ask["period"])
    parts = ["mf query", "--metrics " + ",".join(ask["metrics"])]
    if ask["group_by"]:
        parts.append("--group-by " + ",".join(ask["group_by"]))
    parts += [f'--where "{f}"' for f in filters(ask)]
    return " ".join(parts + [f"--start-time {start:%Y-%m-%d}", f"--end-time {end:%Y-%m-%d}", "--explain"])


def compile_version(change: str) -> dict:
    """One version, in a copy of the dbt project, inside this process (the change is in argv)."""
    from dbt_metricflow.cli.cli_configuration import CLIConfiguration
    from metricflow.engine.metricflow_engine import MetricFlowQueryRequest

    config = CLIConfiguration()
    config.setup()
    queries = {}
    for name, ask in sorted(wanted().items()):
        start, end = span(ask["period"])
        request = MetricFlowQueryRequest.create(
            metric_names=ask["metrics"], group_by_names=ask["group_by"], where_constraints=filters(ask),
            time_constraint_start=start, time_constraint_end=end)
        try:
            sql = config.mf.explain(request).sql_statement.sql
        except Exception as error:  # noqa: BLE001  MetricFlow refuses with its own exception types
            queries[name] = {"command": command(ask), "refused": str(error).strip()}
        else:
            queries[name] = {"command": command(ask), "sql": sql.strip()}
    return queries


def main() -> None:
    env = {**os.environ, "DBT_PROFILES_DIR": ".", "DO_NOT_TRACK": "1", "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    for change in asks.CHANGES:
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "dbt"
            shutil.copytree(ROOT / "dbt", project, ignore=shutil.ignore_patterns("target", "logs", "*.duckdb"))
            shutil.copy(ROOT / "semantic" / f"{change}.yml", project / "models" / "semantic.yml")
            dbt = str(Path(sys.executable).parent / "dbt")
            data = json.dumps({"data": str(ROOT / "data")})
            subprocess.run([dbt, "run", "--vars", data], cwd=project, env=env, check=True, capture_output=True,
                           timeout=200)
            out = Path(temp) / "queries.json"
            subprocess.run([sys.executable, __file__, change, str(out)], cwd=project, env=env, check=True,
                           timeout=250)
            saved = {"fingerprint": asks.fingerprint(ROOT, change), "queries": json.loads(out.read_text())}
            target = ROOT / "src" / "loangate" / "saved_sql" / f"{change}.json"
            target.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")
            refused = sum("refused" in q for q in saved["queries"].values())
            print(change, len(saved["queries"]), "queries,", refused, "refused", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        Path(sys.argv[2]).write_text(json.dumps(compile_version(sys.argv[1])))
    else:
        main()
