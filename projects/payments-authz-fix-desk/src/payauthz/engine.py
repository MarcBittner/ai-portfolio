"""Replays attacks against the real handlers, builds the diff, and scores the result. No model here."""
import difflib
import inspect
import json
from pathlib import Path

from payauthz import data
from payauthz.service import handlers_after, handlers_before
from payauthz.service.errors import Forbidden, Invalid, NotFound

SERVICE = Path(__file__).parent / "service"
VERSIONS = {"before": handlers_before, "after": handlers_after}


def call(version: str, endpoint: str, caller: str, req: dict) -> dict:
    handler = getattr(VERSIONS[version], endpoint)
    db = data.fresh_db()
    try:
        body = handler(db, data.CALLERS[caller], json.loads(json.dumps(req)))
    except (Forbidden, NotFound, Invalid) as e:
        return {"allowed": False, "status": e.status, "body": str(e)}
    except KeyError as e:
        return {"allowed": False, "status": 400, "body": f"unknown or missing {e}"}
    return {"allowed": True, "status": 200, "body": body}


def _exchange(version: str, endpoint: str, plan) -> dict:
    caller, req = plan
    return {"caller": data.CALLERS[caller]["label"], "request": req} | call(version, endpoint, caller, req)


def replay(name: str) -> dict:
    e = data.BY_NAME[name]
    out = {k: e[k] for k in ("name", "route", "kind", "severity", "story")}
    for version in VERSIONS:
        out[version] = {"attack": _exchange(version, name, e["attack"]) if e["attack"] else None,
                        "normal": _exchange(version, name, e["normal"])}
    out["confirmed"] = bool(e["attack"]) and out["before"]["attack"]["allowed"]
    a = out["after"]
    out["closed"] = out["confirmed"] and not a["attack"]["allowed"]
    out["normal_still_works"] = a["normal"]["allowed"]
    return out


def run_all() -> dict:
    results = [replay(e["name"]) for e in data.ENDPOINTS]
    confirmed = [r for r in results if r["confirmed"]]
    return {"results": results, "endpoints": len(results), "confirmed": len(confirmed),
            "closed": sum(r["closed"] for r in confirmed),
            "normal_ok": sum(r["normal_still_works"] for r in results)}


def source(name: str) -> dict:
    return {v: inspect.getsource(getattr(m, name)) for v, m in VERSIONS.items()}


def diff() -> dict:
    lib = (SERVICE / "authkit.py").read_text()
    before = (SERVICE / "handlers_before.py").read_text()
    after = (SERVICE / "handlers_after.py").read_text()
    new_lib = "".join(difflib.unified_diff([], lib.splitlines(True), "/dev/null", "b/payments/authkit.py"))
    handlers = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), "a/payments/handlers.py", "b/payments/handlers.py"))
    return {"library": new_lib, "handlers": handlers}


def keyword_scan(name: str) -> bool:
    """The baseline to beat: flag any handler that never raises Forbidden."""
    return "Forbidden" not in source(name)["before"]


def _score(flagged: set) -> dict:
    truth = {e["name"] for e in data.ENDPOINTS if e["vulnerable"]}
    hit = len(flagged & truth)
    return {"flagged": len(flagged), "real_bugs_found": hit, "real_bugs": len(truth), "false_alarms": len(flagged - truth)}


def evaluate() -> dict:
    names = [e["name"] for e in data.ENDPOINTS]
    return {"replay": _score({n for n in names if replay(n)["confirmed"]}),
            "keyword_scan": _score({n for n in names if keyword_scan(n)})}


def facts() -> str:
    r = run_all()
    bugs = "\n".join(f"- {x['name']} ({x['kind']}): {x['story']}" for x in r["results"] if x["confirmed"])
    return (f"A new shared library named authkit is added and {r['confirmed']} payment API handlers now use it.\n"
            f"Attacks that worked before: {r['confirmed']}. Attacks blocked after: {r['closed']}.\nBugs:\n{bugs}")


def template_description() -> str:
    r = run_all()
    names = ", ".join(x["name"] for x in r["results"] if x["confirmed"])
    return (f"Move authorization into one shared library, authkit, which denies by default. {r['confirmed']} handlers had a bug that a replayed request proved ({names}). "
            f"With this change {r['closed']} of {r['confirmed']} attacks are refused and the normal requests still succeed.")


def check_description(text: str) -> str:
    """Why a model draft is not usable, or an empty string."""
    low = text.lower()
    if "authkit" not in low:
        return "does not name the shared library"
    r = run_all()
    allowed = {str(r["confirmed"]), str(r["closed"]), str(r["endpoints"])}
    wrong = sorted({n for n in _numbers(text) if n not in allowed})
    if wrong:
        return f"states a number the code did not measure ({', '.join(wrong)})"
    for claim in ("all vulnerabilities", "fully secure", "no further", "completely secure"):
        if claim in low:
            return f"claims more than was tested (“{claim}”)"
    return ""


def _numbers(text: str) -> list:
    return [w for w in "".join(c if c.isdigit() else " " for c in text).split()]


_HINTS = {
    "get_transfer": ("iban", "read", "record", "not mine", "beneficiary", "see"),
    "create_transfer": ("send money", "debit", "source account", "drain", "withdraw"),
    "refund_payment": ("refund", "read-only", "viewer"),
    "approve_payout": ("approve", "own payout", "payout", "second person"),
    "update_webhook": ("webhook", "signature", "callback"),
    "adjust_ledger": ("ledger", "internal", "credit", "service token", "balance went up"),
}


def keyword_route(report: str) -> str:
    low = report.lower()
    scores = {name: sum(h in low for h in hints) for name, hints in _HINTS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else ""


def parse_route(answer: str) -> str:
    named = [e["name"] for e in data.ENDPOINTS if e["name"] in answer]
    return named[0] if len(named) == 1 else ""
