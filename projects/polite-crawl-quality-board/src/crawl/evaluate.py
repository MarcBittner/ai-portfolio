"""Run both crawlers and check the properties that matter. Exit 1 if any fails."""

from __future__ import annotations

import asyncio
import sys

from . import quality
from .crawler import crawl
from .diagnose import by_rules

EXPECTED_HELD = {"moved-dns.example", "members-only.example", "redesigned-profiles.example"}
EXPECTED_CAUSE = {"moved-dns.example": "dns", "members-only.example": "login_expired"}


async def evaluate_async(tick: float = 0.02) -> dict:
    polite = await crawl(True, tick=tick)
    naive = await crawl(False, tick=tick)
    q = quality.report(polite["records"])
    causes = {f["host"]: (by_rules(f["wire"]) or {}).get("cause") for f in polite["failures"]}
    banned = ", ".join(naive["banned"]) or "none"
    held = set(q["held"])
    checks = [
        ("Polite crawler is never banned", not polite["banned"], f"banned hosts: {len(polite['banned'])}"),
        ("Naive crawler is banned (the control)", bool(naive["banned"]), f"banned: {banned}"),
        ("Writer queue never exceeds its limit", polite["peak_queue"] <= polite["queue_limit"],
         f"peak {polite['peak_queue']} of {polite['queue_limit']}"),
        ("Intermittent 503s are all recovered", all(h["collected"] == h["pages"] for h in polite["hosts"]
         if h["host"] == "flaky-listings.example"), "flaky-listings.example"),
        ("Release gate holds exactly the broken sources", held == EXPECTED_HELD, ", ".join(sorted(held))),
        ("Hard failures are diagnosed from the trace", all(causes.get(h) == c for h, c in EXPECTED_CAUSE.items()),
         ", ".join(f"{h}: {c}" for h, c in sorted(causes.items()))),
    ]
    return {"checks": [{"name": n, "ok": bool(ok), "evidence": e} for n, ok, e in checks],
            "passed": sum(bool(ok) for _, ok, _ in checks), "total": len(checks)}


def evaluate() -> dict:
    return asyncio.run(evaluate_async())


if __name__ == "__main__":
    result = evaluate()
    for c in result["checks"]:
        print("pass" if c["ok"] else "FAIL", c["name"], "-", c["evidence"])
    sys.exit(0 if result["passed"] == result["total"] else 1)
