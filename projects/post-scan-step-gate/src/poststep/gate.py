"""Replay every scan with and without the change and decide: ship, hold or roll back."""
from functools import lru_cache

from poststep import flow

LIMITS = {"extra_wait_ms": 100, "details_drop": 1.0, "first_percent": 10}


@lru_cache(maxsize=1)
def _scans() -> tuple[flow.Scan, ...]:
    return tuple(flow.scans())


def p95(values: list[int]) -> int:
    ordered = sorted(values)
    return ordered[max(0, -(-95 * len(ordered) // 100) - 1)]


def decide(change: flow.Change) -> dict:
    exposed = [s for s in _scans() if s.bucket < change.percent]
    new = [flow.run_one(change, s) for s in exposed]
    old = [flow.run_one(None, s) for s in exposed]
    n = len(exposed)

    def share(rows: list[dict]) -> float:
        return round(100 * sum(r["reached"] for r in rows) / n, 1)

    m = {
        "scans": n,
        "wait_before_ms": p95([r["wait_ms"] for r in old]),
        "wait_after_ms": p95([r["wait_ms"] for r in new]),
        "details_before": share(old),
        "details_after": share(new),
        "broken": sum(r["broken"] for r in new),
        "paid_twice": sum(r["paid"] == 2 for r in new),
        "watched": sum(r["watched"] for r in new),
    }
    extra = m["wait_after_ms"] - m["wait_before_ms"]
    drop = round(m["details_before"] - m["details_after"], 1)
    checks = [
        _check("Old apps keep working", m["broken"] == 0, f"{m['broken']} screens left blank", "none", True,
               "Send the video card only to app versions that can draw it."),
        _check("One reward per watch", m["paid_twice"] == 0, f"{m['paid_twice']} receipts paid twice", "none", True,
               "Key the reward on the receipt, so a repeated message is ignored."),
        _check("Points show as fast as before", extra <= LIMITS["extra_wait_ms"], f"{extra:+d} ms at p95",
               f"at most +{LIMITS['extra_wait_ms']} ms", False, "Draw the screen first and load the video offer after it."),
        _check("People still reach their receipt", drop <= LIMITS["details_drop"], f"{-drop:+.1f} points" if drop else "no change",
               f"at most -{LIMITS['details_drop']} points", False, "Put the video below the points and do not make the screen wait for it."),
        _check("Start small", change.percent <= LIMITS["first_percent"], f"{change.percent}% of scans",
               f"first release at most {LIMITS['first_percent']}%", False, "Open it to 10% or less first, then widen."),
    ]
    failed = [c for c in checks if not c["ok"]]
    verdict = "ROLL BACK" if any(c["severe"] for c in failed) else "HOLD" if failed else "SHIP"
    return {"verdict": verdict, "metrics": m, "checks": checks}


def _check(name: str, ok: bool, got: str, limit: str, severe: bool, fix: str) -> dict:
    return {"name": name, "ok": ok, "got": got, "limit": limit, "severe": severe, "fix": "" if ok else fix}
