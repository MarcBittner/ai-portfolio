"""Run once at image build: make the world, run the dbt models, compute curves, ranges and the count."""

import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

from infusionsave import report, world

ROOT = Path(__file__).resolve().parents[2]
RESULT = Path(__file__).resolve().parent / "data" / "result.json"
TABLES = {
    "as_of": "rep VARCHAR, day DATE",
    "members": "member_id INT, employer_id INT, medicine VARCHAR, rhythm_days INT, move_day DATE, needs_hospital BOOLEAN",
    "claims": "claim_id VARCHAR, version INT, kind VARCHAR, member_id INT, employer_id INT, medicine VARCHAR, infusion_day DATE, "
              "received_day DATE, pos INT, units INT, paid_cents BIGINT",
    "care_notes": "member_id INT, infusion_day DATE, noted_day DATE, note VARCHAR",
}


def load(w: world.World, db: Path) -> None:
    rows = {"as_of": [dict(rep=k, day=v) for k, v in world.AS_OF.items()], "members": w.members, "claims": w.claims, "care_notes": w.notes}
    with duckdb.connect(str(db)) as con:
        for name, columns in TABLES.items():
            path = db.parent / f"{name}.csv"
            keys = [c.split()[0] for c in columns.split(", ")]
            with path.open("w", newline="") as f:
                out = csv.DictWriter(f, keys)
                out.writeheader()
                out.writerows(rows[name])
            spec = ", ".join(f"'{c.split()[0]}': '{c.split()[1]}'" for c in columns.split(", "))
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('{path}', header=true, columns={{{spec}}})")


def dbt(db: Path, *args: str) -> None:
    project = ROOT / "dbt"
    work = db.parent
    command = [str(Path(sys.executable).parent / "dbt"), *args, "--project-dir", str(project), "--profiles-dir", str(project),
               "--target-path", str(work / "target"), "--log-path", str(work / "logs")]
    subprocess.run(command, check=True, env={**os.environ, "DUCKDB_PATH": str(db)}, timeout=280)


def build(w: world.World, workdir: Path, dbt_command: str = "run") -> dict:
    db = workdir / "plan.duckdb"
    load(w, db)
    dbt(db, dbt_command)
    with duckdb.connect(str(db), read_only=True) as con:
        return report.assemble(con, w)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        result = build(world.make(), Path(tmp), "build")
    RESULT.parent.mkdir(exist_ok=True)
    RESULT.write_text(json.dumps(result, separators=(",", ":")))
    print(json.dumps(result["count"], indent=1))
    for wait, r in result["waits"].items():
        print(wait, r["sentence"], "|", {g["key"]: (len(g["rows"]), g["cents"]) for g in r["groups"]})


if __name__ == "__main__":
    main()
