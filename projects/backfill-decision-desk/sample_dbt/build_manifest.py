"""Compiles this dbt project and keeps the parts of manifest.json the app reads.

Needs dbt-duckdb: pip install dbt-duckdb && python sample_dbt/build_manifest.py
"""

import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "src" / "backfill" / "sample" / "manifest.json"
KEEP = {
    "nodes": ["unique_id", "name", "resource_type", "relation_name", "compiled_code", "config", "depends_on"],
    "sources": ["unique_id", "name", "source_name", "identifier", "relation_name", "loaded_at_field", "description", "config", "columns"],
    "exposures": ["unique_id", "name", "label", "type", "owner", "depends_on", "config"],
}
CONFIG = ["materialized", "incremental_strategy", "unique_key", "event_time", "meta"]


def trim(kind, entry):
    out = {k: entry[k] for k in KEEP[kind] if k in entry}
    out["config"] = {k: v for k, v in entry.get("config", {}).items() if k in CONFIG and v}
    if "depends_on" in out:
        out["depends_on"] = {"nodes": entry["depends_on"].get("nodes", [])}
    if "columns" in out:
        out["columns"] = {c: {"name": c} for c in entry["columns"]}
    return out


with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(["dbt", "compile", "--profiles-dir", ".", "--target-path", tmp, "--log-path", tmp], cwd=HERE, check=True)
    full = json.loads((Path(tmp) / "manifest.json").read_text())
slim = {"metadata": {k: full["metadata"][k] for k in ("dbt_schema_version", "dbt_version", "project_name", "adapter_type")}}
for kind in KEEP:
    slim[kind] = {uid: trim(kind, e) for uid, e in full[kind].items()}
OUT.write_text(json.dumps(slim, indent=1) + "\n")
