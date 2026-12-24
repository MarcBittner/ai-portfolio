"""Runs `dbt parse` on sample_dbt and writes the fields this app reads to the sample manifest."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
KEEP = ("unique_id", "resource_type", "name", "label", "type", "owner", "package_name", "fqn", "database", "schema",
        "alias", "identifier", "source_name", "attached_node", "meta")


def parse(project: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["dbt", "--no-use-colors", "parse", "--project-dir", ".", "--profiles-dir", "."],
                          cwd=project, capture_output=True, text=True)


def trim(node: dict) -> dict:
    out = {k: node[k] for k in KEEP if node.get(k)}
    out["depends_on"] = {"nodes": node.get("depends_on", {}).get("nodes", [])}
    out["config"] = {k: v for k, v in node.get("config", {}).items() if k in ("materialized", "enabled", "meta") and v}
    return out


def build() -> str:
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "p"
        shutil.copytree(ROOT / "sample_dbt", project, ignore=shutil.ignore_patterns("target", "logs", "*.duckdb"))
        done = parse(project)
        if done.returncode:
            raise SystemExit(done.stdout + done.stderr)
        full = json.loads((project / "target" / "manifest.json").read_text())
    kept = {part: {k: trim(v) for k, v in sorted(full[part].items())} for part in ("nodes", "sources", "exposures")}
    version = {"dbt_schema_version": full["metadata"]["dbt_schema_version"]}
    return json.dumps({"metadata": version, **kept}, indent=1) + "\n"


if __name__ == "__main__":
    (ROOT / "src" / "stackdesk" / "sample" / "manifest.json").write_text(build())
