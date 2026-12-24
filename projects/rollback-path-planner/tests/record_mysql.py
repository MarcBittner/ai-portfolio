"""Asks a real MySQL 8.0 what it says to every case, and stores the answers for the tests.

    python tests/record_mysql.py --socket /tmp/mysqlref/s.sock

Only needed when mysql_cases.yaml changes. Works in a scratch database named rollbackpath_ref.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import yaml

from rollbackpath.bundle import read, sample_files
from rollbackpath.plan import bridge

HERE = Path(__file__).parent


def release(ask) -> dict:
    """Runs every statement of the sample release before, after and with the repair, with ? replaced by 1."""
    files = sample_files()
    r = read(files)
    stages = {"before": "", "migrated": files["db/migration.up.sql"]}
    stages["repaired"] = stages["migrated"] + bridge(r)
    stages["down"] = stages["migrated"] + files["db/migration.down.sql"]
    clean = "DROP TABLE feedback, staff;" + files["db/schema.before.sql"] + (
        "INSERT INTO staff (full_name, unit_name) VALUES ('seed', 'seed');"
        "INSERT INTO feedback (staff_id, message) VALUES (1, 'seed');")
    out = {}
    for stage, change in stages.items():
        out[stage] = {version: [list(ask(q.statement.text.replace("?", "1"), seed=clean + change)) for q in queries]
                      for version, queries in (("previous", r.previous), ("current", r.current))}
    review = "INSERT INTO feedback (staff_id, message, channel, status) VALUES (1, 'x', 'app', 'in_review');"
    out["down with an in_review row"] = list(ask(
        files["db/migration.down.sql"].strip().rstrip(";"), seed=clean + stages["migrated"] + review))
    return out


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--socket", required=True)
    socket = args.parse_args().socket
    cases = yaml.safe_load((HERE / "mysql_cases.yaml").read_text())
    fresh = ("DROP DATABASE IF EXISTS rollbackpath_ref; CREATE DATABASE rollbackpath_ref; USE rollbackpath_ref;\n"
             + cases["schema"])
    rows = ("INSERT INTO staff (name) VALUES ('seed');\n"
            "INSERT INTO feedback (staff_id, message, channel) VALUES (1, 'seed', 'app');\n")

    def ask(sql: str, strict: bool = True, seed: str = rows) -> tuple[int, str]:
        mode = "SET SESSION sql_mode = CONCAT('NO_ENGINE_SUBSTITUTION', '%s');\n" % (
            ",STRICT_TRANS_TABLES" if strict else "")
        run = subprocess.run(["mysql", "--no-defaults", "-uroot", "-S", socket],
                             input=mode + fresh + seed + sql + ";", text=True, capture_output=True, check=False)
        found = re.search(r"ERROR (\d+) \(\w+\) at line \d+: (.*)", run.stderr)
        return (int(found[1]), found[2].replace("rollbackpath_ref.", "")) if found else (0, "")

    version = subprocess.run(["mysql", "--no-defaults", "-uroot", "-S", socket, "-Nse", "SELECT VERSION()"],
                             text=True, capture_output=True, check=True).stdout.strip()
    out = {"server": version, "statements": [], "changes": []}
    for case in cases["statements"]:
        code, message = ask(case["sql"], case.get("strict", True))
        out["statements"].append({"sql": case["sql"], "code": code, "message": message})
    for case in cases["changes"]:
        for way in ("INSTANT", "INPLACE", "COPY"):
            code, message = ask(f"{case['sql']}, ALGORITHM={way}", seed="")
            if code not in (1845, 1846):
                break
        out["changes"].append({"sql": case["sql"], "result": code or way, "message": message})
    out["release"] = release(ask)
    (HERE / "mysql_recorded.json").write_text(json.dumps(out, indent=1) + "\n")
    for group, key in (("statements", "code"), ("changes", "result")):
        for case, got in zip(cases[group], out[group], strict=True):
            if case["expect"] != got[key]:
                print("differs from the hand answer:", case["expect"], got)


if __name__ == "__main__":
    main()
