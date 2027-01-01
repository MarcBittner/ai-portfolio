"""Development only: asks dbt to compile the project and copies the SQL into dbt/compiled."""

import json
import os
import sys
import tempfile
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

from memberdesk import generate, warehouse
from memberdesk.stand_in import AnalyticsStandIn

LEAK_TEST = "no_topic_or_address_for_analysts"


def dev_database(path: Path, params: generate.Params) -> None:
    data = generate.month(params)
    tool = AnalyticsStandIn()
    for received, event in data["sends"]:
        tool.send(event, received)
    with duckdb.connect(str(path)) as db:
        warehouse.load_raw(db, tool.kept, data["bills"])


def dbt(command: list[str], folder: Path, database: Path):
    os.environ["MEMBERS_DUCKDB"] = str(database)
    os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    return dbtRunner().invoke(
        [*command, "--project-dir", str(warehouse.DBT), "--profiles-dir", str(warehouse.DBT),
         "--target-path", str(folder / "target"), "--log-path", str(folder / "logs"), "--quiet"])


def compiled(folder: Path) -> dict[str, str]:
    database = folder / "warehouse.duckdb"
    dev_database(database, generate.Params(visitors=50, november_visitors=10))
    result = dbt(["compile"], folder, database)
    if not result.success:
        raise RuntimeError(result.exception or "dbt compile failed")
    manifest = json.loads((folder / "target" / "manifest.json").read_text())
    nodes = {n["name"]: n for n in manifest["nodes"].values() if n["resource_type"] == "model" or n["name"] == LEAK_TEST}
    models = {k: v for k, v in nodes.items() if v["resource_type"] == "model"}
    order: list[str] = []

    def visit(name):
        if name in order:
            return
        for parent in sorted(models[name]["depends_on"]["nodes"]):
            if parent.startswith("model."):
                visit(parent.split(".")[-1])
        order.append(name)

    for name in sorted(models):
        visit(name)
    files = {f"{name}.sql": node["compiled_code"].strip() + "\n" for name, node in nodes.items()}
    files["order.json"] = json.dumps(order, indent=1) + "\n"
    return files


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        files = compiled(Path(folder))
    target = warehouse.DBT / "compiled"
    target.mkdir(exist_ok=True)
    for old in target.iterdir():
        old.unlink()
    for name, text in files.items():
        (target / name).write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
