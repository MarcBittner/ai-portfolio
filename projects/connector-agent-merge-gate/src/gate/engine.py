import ast
import difflib
import importlib
from pathlib import Path

from .data import BY_ID, CHANGES

GATES = {"tests": "Unit tests", "contract": "Data contract", "security": "Security scan", "cost": "API call budget"}
CALL_BUDGET = 2
FX = {"USD": 1.0, "EUR": 1.08}
ADVICE = {
    "contract": "Make the invoice reconciliation check required for every connector. Agent tests use one tidy row and miss duplicates, currencies and time zones.",
    "tests": "Require an empty value and a zero case in every agent-written test set.",
    "security": "Give agents a secrets helper and a logging helper, and keep the scan blocking.",
    "cost": "Put batch lookups in the connector template so agents copy the cheap path.",
}


class Api:
    """Stands in for the platform API and counts the calls a change makes."""

    def __init__(self):
        self.calls = 0

    def campaign_name(self, campaign_id):
        self.calls += 1
        return campaign_id.replace("-", " ").title()

    def campaign_names(self, ids):
        self.calls += 1
        return {i: i.replace("-", " ").title() for i in ids}

    def usd_rate(self, currency):
        return FX[currency]

    def account_utc_offset(self):
        return -8

    def secret(self, name):
        return f"<{name} from vault>"

    def authorize(self, token):
        pass


def _path(change_id, rev):
    return Path(__file__).parent / "changes" / f"{change_id.lower().replace('-', '')}_v{rev}.py"


def has_fix(change_id):
    return _path(change_id, 2).exists()


def _run(change_id, rev, rows):
    module = importlib.import_module(f"gate.changes.{_path(change_id, rev).stem}")
    api = Api()
    return module.transform([dict(r) for r in rows], api), api


def _result(ok, detail, **extra):
    return {"ok": ok, "detail": detail, **extra}


def run_tests(change, rev):
    for n, (rows, expected) in enumerate(change["tests"], 1):
        try:
            got = round(sum(o["spend_usd"] for o in _run(change["id"], rev, rows)[0]), 2)
        except Exception as e:
            return _result(False, f"Test {n} of {len(change['tests'])} crashed: {type(e).__name__}: {e}")
        if got != expected:
            return _result(False, f"Test {n}: expected {expected}, got {got}")
    return _result(True, f"{len(change['tests'])} of {len(change['tests'])} passed")


def run_contract(change, rev):
    try:
        out = _run(change["id"], rev, change["rows"])[0]
    except Exception as e:
        return _result(False, f"Sync crashed on real-shaped rows: {type(e).__name__}", gap_usd=change["invoice_usd"])
    total = round(sum(o["spend_usd"] for o in out), 2)
    gap = round(abs(total - change["invoice_usd"]), 2)
    if gap > 0.01:
        return _result(False, f"Loads ${total:,.2f}. The platform billed ${change['invoice_usd']:,.2f}.", gap_usd=gap)
    daily = {}
    for o in out:
        daily[o["date"]] = daily.get(o["date"], 0) + o["spend_usd"]
    wrong = [d for d, v in change.get("daily_usd", {}).items() if round(daily.get(d, 0), 2) != v]
    if wrong:
        gap = round(sum(abs(daily.get(d, 0) - v) for d, v in change["daily_usd"].items()) / 2, 2)
        d = wrong[0]
        return _result(False, f"Total matches, but {d} shows ${daily.get(d, 0):,.2f} and the platform billed ${change['daily_usd'][d]:,.2f} that day.", gap_usd=gap)
    return _result(True, f"Matches the platform invoice, ${total:,.2f}", gap_usd=0.0)


def scan(source):
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            names = " ".join(t.id.lower() for t in node.targets if isinstance(t, ast.Name))
            if any(k in names for k in ("token", "secret", "password", "key")) and len(node.value.value) >= 12:
                found.append(f"Line {node.lineno}: credential written into the code")
        if isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name in ("eval", "exec"):
                found.append(f"Line {node.lineno}: {name}() runs arbitrary code")
            if name in ("print", "debug", "info", "warning", "error") and any("email" in ast.dump(a).lower() for a in node.args):
                found.append(f"Line {node.lineno}: a person's email address is written to the log")
    return found


def run_security(change, rev):
    found = scan(_path(change["id"], rev).read_text())
    return _result(not found, "; ".join(found) or "No credentials, personal data in logs, or eval")


def run_cost(change, rev):
    try:
        calls = _run(change["id"], rev, change["rows"])[1].calls
    except Exception:
        return _result(True, "Not measured: the sync crashed (see the other gates)", calls=0)
    ok = calls <= CALL_BUDGET
    return _result(ok, f"{calls} API calls for {len(change['rows'])} rows, budget {CALL_BUDGET}", calls=calls)


RUNNERS = {"tests": run_tests, "contract": run_contract, "security": run_security, "cost": run_cost}


def evaluate(change_id, rev=1, gates=tuple(GATES)):
    change = BY_ID[change_id]
    results = {g: run(change, rev) for g, run in RUNNERS.items()}
    failed = [g for g in GATES if g in gates and not results[g]["ok"]]
    return {
        "id": change_id, "connector": change["connector"], "summary": change["summary"], "rev": rev, "agent_usd": change["agent_usd"], "has_fix": has_fix(change_id),
        "results": results, "verdict": "blocked" if failed else "merge", "failed": failed,
    }


def board(gates=tuple(GATES), fixed=()):
    rows = [evaluate(c["id"], 2 if c["id"] in fixed and has_fix(c["id"]) else 1, gates) for c in CHANGES]
    merged = [r for r in rows if r["verdict"] == "merge"]
    escaped = [r for r in merged if any(not x["ok"] for x in r["results"].values())]
    focus = []
    for gate, label in GATES.items():
        hit = [r for r in rows if not r["results"][gate]["ok"]]
        if hit:
            focus.append({"gate": gate, "label": label, "on": gate in gates, "changes": [f"{r['id']} {r['connector']}" for r in hit],
                          "usd": round(sum(r["results"][gate].get("gap_usd", 0) for r in hit), 2), "advice": ADVICE[gate]})
    focus.sort(key=lambda f: (-f["usd"], -len(f["changes"])))
    return {
        "changes": rows, "focus": focus,
        "totals": {
            "queued": len(rows), "merge": len(merged), "blocked": len(rows) - len(merged),
            "escaped": [r["id"] for r in escaped],
            "escaped_usd": round(sum(r["results"]["contract"].get("gap_usd", 0) for r in escaped), 2),
            "agent_usd_per_merge": round(sum(r["agent_usd"] * r["rev"] for r in rows) / len(merged), 2) if merged else None,
        },
    }


def detail(change_id, rev=1, gates=tuple(GATES)):
    out = evaluate(change_id, rev, gates)
    source = _path(change_id, rev).read_text()
    out["source"] = source
    out["diff"] = "".join(difflib.unified_diff(_path(change_id, 1).read_text().splitlines(True), source.splitlines(True), "revision 1", "revision 2", n=2)) if rev == 2 else ""
    return out
