"""Diagnosis from run evidence, a fix owner for each cause, and the reliability goals the service is held to."""

from __future__ import annotations

OWNERS = {"platform": "Platform (connector team)", "partner": "Partner engineering", "product": "Product"}


def _has(ev: list[dict], kind: str, sub: str = "") -> list[dict]:
    return [e for e in ev if e["kind"] == kind and sub in e["note"]]


def diagnose(res: dict) -> list[dict]:
    ev, rec, out = res["events"], res["reconciliation"], []

    def add(i, title, evidence, cause, fix, owner, test):
        out.append({"id": i, "title": title, "evidence": evidence[:3], "cause": cause, "fix": fix,
                    "owner": OWNERS[owner], "acceptance_test": test})

    immediate = _has(ev, "retry", "retried at once")
    if immediate:
        add("D-RATE", "Client hammers a rate-limited API", [f"t={e['t']}s page {e['page']}: {e['note']}" for e in immediate],
            "Retries fire at once and ignore Retry-After, so every retry is rejected and counts against the limit.",
            "Wait max(Retry-After, exponential backoff with jitter) and cap attempts.", "platform",
            "Fake provider with 3 calls per 10s: all pages stored, no retry sent before Retry-After elapses.")
    if _has(ev, "fail", "does not refresh"):
        add("D-AUTH", "Expired token ends the run", [f"t={e['t']}s page {e['page']}: {e['note']}" for e in _has(ev, "fail", "does not refresh")],
            "A 401 is treated as final; the refresh token is never used.", "On 401 refresh once and retry the same page; a second 401 pages the owner.", "platform",
            "Revoke the token after page 3: the run completes with one refresh and no repeated page.")
    if _has(ev, "drift"):
        add("D-SCHEMA", "Provider renamed a field mid-API", [f"t={e['t']}s page {e['page']}: {e['note']}" for e in _has(ev, "drift")],
            "Page 3 returns `rev` where `version` is expected. Retrying cannot help, and the run stops at the last good checkpoint.",
            "Quarantine the page, keep the checkpoint, add a versioned adapter and a contract test on the provider payload; ask the partner for the change notice.",
            "partner", "Contract test fails on a payload without `version`; adapter maps `rev` and the replayed page applies.")
    if _has(ev, "duplicates"):
        add("D-IDEMP", "Replay writes duplicate rows", [f"t={e['t']}s page {e['page']}: {e['note']}" for e in _has(ev, "duplicates")],
            "Rows are appended without a key, so a restart doubles what was already stored.",
            "Upsert on (tenant, object id) and apply only a higher version; save the cursor after the write.", "platform",
            "Kill the worker after page 3, rerun: stored rows equal source objects and the replay reports duplicates skipped.")
    crash = _has(ev, "crash")
    if crash and not _has(ev, "resume"):
        add("D-CKPT", "Restart begins again at page 1", [f"t={e['t']}s: {e['note']}" for e in crash],
            "No cursor is saved, so recovery refetches every page and spends the rate limit twice.",
            "Persist the cursor after each applied page.", "platform", "Crash on page 3: the next run starts at page 3.")
    unavailable = [e for e in _has(ev, "fail") if "503" in e["note"] or "429" in e["note"]]
    if unavailable and not immediate:
        add("D-AVAIL", "Run gives up on a transient error", [f"t={e['t']}s page {e['page']}: {e['note']}" for e in unavailable],
            "The attempt budget is spent before the provider recovers.", "Back off with jitter within a run deadline and resume from the checkpoint next run.",
            "platform", "Provider returns 503 on every fourth call: the run completes.")
    if rec["coverage_pct"] < 100 and res["final"] != "complete":
        add("D-COVER", "Posture results are built on a partial sync", [f"coverage {rec['coverage_pct']}% ({rec['stored_distinct']} of {rec['source_objects']} objects)"],
            "Findings from a partial store look complete unless the product says otherwise.",
            "Show coverage next to every finding and hold the 'posture OK' state until coverage is 100%.", "product",
            "A run that stops at 42% shows a 'partial view' banner and no green status.")
    return out


BASELINE = {"days": 30, "runs": 240, "failed": 2, "stale_over_15m": 9, "syncs_measured": 240}
GOALS = {"success": 0.99, "freshness": 0.95}


def slo(session_runs: list[dict]) -> dict:
    runs = BASELINE["runs"] + len(session_runs)
    failed = BASELINE["failed"] + sum(1 for r in session_runs if r.get("final") != "complete")
    success = 1 - failed / runs
    budget = int(runs * (1 - GOALS["success"]))
    stale = BASELINE["stale_over_15m"] + sum(1 for r in session_runs if r.get("final") != "complete")
    fresh = 1 - stale / runs
    return {"runs": runs, "failed": failed, "success_pct": round(100 * success, 2), "success_goal_pct": 99,
            "error_budget_runs": budget, "error_budget_left": budget - failed,
            "freshness_pct": round(100 * fresh, 2), "freshness_goal_pct": 95,
            "state": "exhausted" if failed > budget else "at risk" if budget - failed <= 1 else "healthy",
            "window": f"last {BASELINE['days']} days plus the runs you made here"}
