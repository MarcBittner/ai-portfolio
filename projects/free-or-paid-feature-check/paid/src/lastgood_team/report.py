"""A month's checks and approvals on one page, for whoever answers for the data."""

import datetime
import json
from pathlib import Path

from lastgood.read import plural


def lines(profile_path, name):
    try:
        with open(Path(profile_path).with_name(name), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []


def run(args):
    month = args.month or datetime.datetime.now(datetime.UTC).strftime("%Y-%m")
    checks = [e for e in lines(args.profile, "lastgood-history.jsonl") if e["when"].startswith(month)]
    approved = [e for e in lines(args.profile, "lastgood-approvals.jsonl") if e["when"].startswith(month)]
    changed = sum(1 for e in checks if e["changes"])
    signed = sum(1 for e in approved if e["verified"])
    print(f"Summary for {month}")
    print(f"- {plural(len(checks), 'check')}, {changed} with changes")
    print(f"- {plural(len(approved), 'approval')}, {signed} by a signed-in account")
    if not checks and not lines(args.profile, "lastgood-history.jsonl"):
        print("- No history of checks was found beside the profile.")
    return 0


def register(command):
    c = command("report", "summarise a month of checks and approvals", run)
    c.add_argument("--month", help="YYYY-MM (default: this month)")
