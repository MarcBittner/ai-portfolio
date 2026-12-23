"""Runs the SQL that dbt compiled, checks each source, and publishes only what can be trusted."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from outcomes import sources

MANIFEST = Path(__file__).resolve().parents[2] / "dbt" / "target" / "manifest.json"
MARTS = ["mart_completion", "mart_attendance", "mart_college", "mart_employment"]
VOLUME_TOLERANCE = 0.05


@dataclass
class Run:
    con: duckdb.DuckDBPyConnection
    health: pd.DataFrame
    checks: pd.DataFrame
    bad: set[str] = field(default_factory=set)  # node ids that are wrong or downstream of something wrong
    held: list[str] = field(default_factory=list)


def read_manifest(path: Path = MANIFEST) -> dict:
    return json.loads(path.read_text())


def _ordered(models: dict) -> list[str]:
    done: list[str] = []

    def visit(uid: str) -> None:
        if uid in done:
            return
        for dep in models[uid]["depends_on"]["nodes"]:
            if dep in models:
                visit(dep)
        done.append(uid)

    for uid in sorted(models):
        visit(uid)
    return done


def source_health(frames: dict, arrived: dict) -> pd.DataFrame:
    expected = sources.generate()
    rows = []
    for name, (how, max_hours) in sources.SOURCES.items():
        age = (sources.NOW - arrived[name]).total_seconds() / 3600
        want = expected[name]
        got = frames[name]
        problems = []
        if age > max_hours:
            problems.append(f"late: {age / 24:.0f} days old")
        if abs(len(got) - len(want)) > VOLUME_TOLERANCE * len(want):
            problems.append(f"row count {len(got):,}, expected about {len(want):,}")
        missing = sorted(set(want.columns) - set(got.columns))
        if missing:
            problems.append(f"column missing: {', '.join(missing)}")
        rows.append({"source": name, "status": "PROBLEM" if problems else "ok",
                     "what is wrong": "; ".join(problems), "rows": len(got), "how it arrives": how})
    return pd.DataFrame(rows)


def run(incident: str, manifest: dict | None = None) -> Run:
    manifest = manifest or read_manifest()
    frames, arrived = sources.load(incident)
    con = duckdb.connect(":memory:", config={"enable_external_access": False, "threads": 1})
    con.execute("create schema raw")
    for name, frame in frames.items():
        con.register("incoming", frame)
        con.execute(f"create table raw.{name} as select * from incoming")
        con.unregister("incoming")

    health = source_health(frames, arrived)
    unhealthy = set(health[health.status != "ok"].source)
    bad = {uid for uid, s in manifest["sources"].items() if s["name"] in unhealthy}

    nodes = manifest["nodes"]
    models = {uid: n for uid, n in nodes.items() if n["resource_type"] == "model"}
    checks, errored = [], set()
    for uid in _ordered(models):
        node = models[uid]
        deps = set(node["depends_on"]["nodes"])
        if deps & errored:
            errored.add(uid)
            checks.append({"check": f"build {node['name']}", "result": "skipped", "detail": "an input did not build"})
            continue
        kind = "view" if node["config"]["materialized"] == "view" else "table"
        try:
            con.execute(f"create {kind} {node['relation_name']} as {node['compiled_code']}")
            if kind == "view":
                con.execute(f"select * from {node['relation_name']} limit 0")
        except duckdb.Error as e:
            errored.add(uid)
            checks.append({"check": f"build {node['name']}", "result": "FAILED", "detail": str(e).splitlines()[0]})
    bad |= errored

    for uid, node in sorted(nodes.items()):
        if node["resource_type"] != "test":
            continue
        deps = set(node["depends_on"]["nodes"])
        if deps & errored:
            continue
        failing = con.execute(f"select count(*) from ({node['compiled_code']}) t").fetchone()[0]
        checks.append({"check": node["name"], "result": "FAILED" if failing else "passed",
                       "detail": f"{failing} failing rows" if failing else ""})
        if failing:
            bad.add(node.get("attached_node") or min(deps))

    for uid in _ordered(models):
        if set(models[uid]["depends_on"]["nodes"]) & bad:
            bad.add(uid)

    held = [models[u]["name"] for u in _ordered(models) if u in bad and models[u]["name"] in MARTS]
    return Run(con=con, health=health, checks=pd.DataFrame(checks), bad=bad, held=held)


def publish(run_: Run, previous: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Held marts keep the last good numbers."""
    out = dict(previous)
    for mart in MARTS:
        if mart not in run_.held:
            out[mart] = run_.con.execute(f"select * from {mart} order by all").df()
    return out
