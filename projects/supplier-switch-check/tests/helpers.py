import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = os.environ.get("NODE", "node")
FETCHED = "2026-12-15"
ALL_RULES = {"direction": True, "join_pending": True, "own_transfers": True}
DRAFT = {"direction": False, "join_pending": False, "own_transfers": False}


def node(script, *args):
    run = subprocess.run([NODE, str(ROOT / "dist/server" / script), *map(str, args)], capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stderr
    return run.stdout


def sample(directory, *args):
    node("sample-cli.js", "--out", directory, *args)
    return Path(directory) / "current.json", Path(directory) / "new.json"


def imported(path, rules):
    return {p["person"]: p for p in json.loads(node("import-cli.js", path, "--rules", json.dumps(rules)))["people"]}


def side(person, own_transfers, definition="v2", edit=None):
    keep = ("supplier", "accounts", "records", "problems", "counts", "raw_hash", "rules_hash")
    return {**{k: person[k] for k in keep}, "own_transfers": own_transfers, "definition": {"base": definition, "edit": edit}}


def job(person, left, right, mode="suppliers", detail=False, rule=("3500", 5)):
    return {"op": "compare", "id": 1, "person": person, "mode": mode, "fetched_on": FETCHED, "left": left, "right": right,
            "lender_rule": {"min_income": rule[0], "max_days_below_zero": rule[1]}, "detail": detail}


def made(records, accounts=None, **kw):
    """A side built by hand: (date, cents, direction, text[, account[, status]])."""
    accounts = accounts or [{"id": "chk", "kind": "deposit", "name": "Checking", "mask": "1111", "balance_cents": 500000}]
    rows = []
    for i, r in enumerate(records):
        day, cents, direction, text, account, status = (*r, *(None,) * (6 - len(r)))
        rows.append({"ref": i, "account": account or accounts[0]["id"], "date": day, "cents": cents, "direction": direction,
                     "text": text, "status": status or "posted"})
    person = {"supplier": "test", "accounts": accounts, "records": rows, "problems": [], "raw_hash": "raw", "rules_hash": "rules",
              "counts": {"used": len(rows), "joined": 0, "dropped": 0, "not_understood": 0}}
    return side(person, kw.pop("own_transfers", True), **kw)
