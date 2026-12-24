"""Have dbt compile the project, and keep the SQL it produced in plan.json."""

import json
import os
import tempfile
from graphlib import TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("plan.json")


def compile_plan(project: Path = ROOT / "dbt", out: Path = OUT) -> Path:
    from dbt.cli.main import dbtRunner

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DUCKDB_PATH"] = str(Path(tmp) / "warehouse.duckdb")
        os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "False"
        result = dbtRunner().invoke(
            ["compile", "--quiet", "--project-dir", str(project), "--profiles-dir", str(project),
             "--target-path", tmp, "--log-path", tmp]
        )
        if not result.success:
            raise RuntimeError(f"dbt compile failed: {result.exception}")
        nodes = json.loads((Path(tmp) / "manifest.json").read_text())["nodes"]

    models = {k: n for k, n in nodes.items() if n["resource_type"] == "model"}
    order = TopologicalSorter({k: [d for d in n["depends_on"]["nodes"] if d in models] for k, n in models.items()})
    plan = {
        "models": [
            {"name": models[k]["name"], "relation": models[k]["relation_name"], "sql": models[k]["compiled_code"]}
            for k in order.static_order()
        ],
        "tests": sorted(
            (
                {"name": n["name"], "sql": n["compiled_code"].strip().rstrip(";")}
                for n in nodes.values()
                if n["resource_type"] == "test"
            ),
            key=lambda t: t["name"],
        ),
    }
    out.write_text(json.dumps(plan, indent=1))
    return out


if __name__ == "__main__":
    print(compile_plan())
