"""The files that go to the client's workspace, and the note that goes to the client."""
import hashlib
import json

import yaml

from .config import Config, to_yaml
from .gate import Gate
from .replay import Replay
from .sqlgen import build_sql

JOB = {
    "bundle": {"name": "nav-move-vs-benchmark"},
    "variables": {"warehouse_id": {"description": "SQL warehouse that runs the check"}},
    "resources": {"jobs": {"nav_move_vs_benchmark": {
        "name": "nav-move-vs-benchmark",
        "max_concurrent_runs": 1,
        "tasks": [{"task_key": "run_check", "sql_task": {
            "warehouse_id": "${var.warehouse_id}", "file": {"path": "./check.sql"}}}],
    }}},
    "targets": {"client": {"mode": "production", "default": True}},
}


def client_note(gate: Gate, run: Replay, unread: list[str], budget: int) -> str:
    n = run.counts
    out = [
        "# NAV move check: what we found on your own history", "",
        (f"We replayed the check over {n['days']} business days and {n['fund_days']} fund-days, with the "
        f"{n['errors']} errors from your log."), "",
        f"- Known errors stopped by the check: {n['caught']}",
        f"- Known errors held for a person because an input was missing: {n['held']}",
        f"- Known errors missed: {n['missed']}",
        f"- False alarms: {n['false_alarms']}, or {n['false_alarms_a_month']} a month (limit {budget})", "",
    ]
    ask = [q for q in gate.questions if q["status"] == "ask"]
    if ask:
        out += ["## Please confirm", ""]
        for i, q in enumerate(ask, 1):
            out += [f"{i}. **{q['text']}.** Your text leads to: {q['asked'].lower()}. {q['effect']} Do you agree?"]
        out.append("")
    for title, status in (("You agreed", "agreed"), ("You declined", "declined"), ("Left out at your request", "left out")):
        rows = [q for q in gate.questions if q["status"] == status]
        if rows:
            out += [f"## {title}", "", *(f"- {q['text']}. {q['effect']}" for q in rows), ""]
    if unread:
        out += ["## In your text, not in this check", "", *(f"- {u}" for u in unread), ""]
    out += ["## How to read these counts", "",
            ("A false alarm is an exception on a day that your log does not list as an error. "
            "If one of them was a real error that nobody logged, tell us and we will replay."), ""]
    return "\n".join(out)


def switch_on_files(c: Config, gate: Gate, run: Replay, inputs: dict[str, str], budget: int) -> dict[str, str]:
    config, sql = to_yaml(c), "CREATE OR REPLACE TABLE nav_check_result AS\n" + build_sql(c)
    evidence = {
        "verdict": gate.verdict,
        "counts": run.counts,
        "false_alarm_limit_a_month": budget,
        "answers": [{k: q[k] for k in ("path", "value", "status", "effect")} for q in gate.questions],
        "accepted_gaps": [{"fund": r["fund"], "nav_date": r["nav_date"], "known_error": r["known_error"]}
                          for r in gate.gaps],
        "sha256": {"check.yaml": _sha(config), "check.sql": _sha(sql),
                   **{f"input {name}": _sha(text) for name, text in inputs.items()}},
    }
    return {
        "check.yaml": config,
        "check.sql": sql,
        "databricks.yml": yaml.safe_dump(JOB, sort_keys=False),
        "evidence.json": json.dumps(evidence, indent=2) + "\n",
    }


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
