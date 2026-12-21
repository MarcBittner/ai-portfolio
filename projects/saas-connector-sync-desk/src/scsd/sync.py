"""The sync engine: one connector, one policy, one scenario. Two policies on purpose: `naive` is the client most
first drafts are (retry at once, no checkpoint, append rows); `resilient` is what the design decisions call for."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from scsd.sim import CONNECTORS, Clock, Provider

DEADLINE_S = 120.0
POLICIES = {
    "naive": {"attempts": 3, "backoff": False, "retry_after": False, "refresh": False, "checkpoint": False, "idempotent": False},
    "resilient": {"attempts": 6, "backoff": True, "retry_after": True, "refresh": True, "checkpoint": True, "idempotent": True},
}
REQUIRED = ("id", "version")


class Crash(Exception):
    pass


@dataclass
class Store:
    rows: list[dict] = field(default_factory=list)
    by_id: dict[str, dict] = field(default_factory=dict)
    cursor: int = 0

    def apply(self, items: list[dict], idempotent: bool) -> dict[str, int]:
        c = {"inserted": 0, "updated": 0, "duplicates_skipped": 0, "duplicates_written": 0}
        for it in items:
            if not idempotent:
                if it["id"] in self.by_id:
                    c["duplicates_written"] += 1
                else:
                    c["inserted"] += 1
                self.rows.append(it)
                self.by_id[it["id"]] = it
                continue
            old = self.by_id.get(it["id"])
            if old is None:
                c["inserted"] += 1
            elif it["version"] > old["version"]:
                c["updated"] += 1
            else:
                c["duplicates_skipped"] += 1
                continue
            self.by_id[it["id"]] = it
        return c


class Ev(list):
    def __init__(self, clock: Clock) -> None:
        super().__init__()
        self.clock = clock

    def add(self, kind: str, note: str, page: int | None = None, status: int | None = None) -> None:
        self.append({"t": round(self.clock.now, 1), "kind": kind, "page": None if page is None else page + 1,
                     "status": status, "note": note})


def _valid(items: list[dict]) -> bool:
    return all(all(k in it for k in REQUIRED) for it in items)


def run_once(p: Provider, store: Store, policy: str, ev: Ev, rng: random.Random, crash_after: int | None = None) -> dict:
    pol = POLICIES[policy]
    clock = p.clock
    started = clock.now
    token = p.valid_token()
    refreshed = False
    stats = {"retries": 0, "waited_s": 0.0, "applied": {"inserted": 0, "updated": 0, "duplicates_skipped": 0, "duplicates_written": 0}}
    cursor: int | None = store.cursor if pol["checkpoint"] else 0
    if cursor:
        ev.add("resume", f"resuming from checkpoint: page {cursor + 1}", cursor)
    status, reason = "complete", ""
    while cursor is not None:
        if clock.now - started > DEADLINE_S:
            status, reason = "partial", "run deadline reached; checkpoint saved for the next run"
            ev.add("deadline", reason, cursor)
            break
        body = None
        for attempt in range(1, pol["attempts"] + 1):
            r = p.list_page(cursor, token)
            if r.status == 200:
                if not _valid(r.body["items"]):
                    status, reason = "failed", "schema drift: required field missing; retrying cannot help"
                    ev.add("drift", f"page {cursor + 1}: items lack `version` (renamed upstream); not retried, page quarantined", cursor, 200)
                    body = False
                    break
                ev.add("ok", f"{len(r.body['items'])} items", cursor, 200)
                body = r.body
                break
            if r.status == 401 and pol["refresh"] and not refreshed:
                token = p.refresh_token()
                refreshed = True
                ev.add("refresh", "token expired; refreshed once, retrying the same page", cursor, 401)
                continue
            if r.status == 401:
                status, reason = "failed", "401 and the client does not refresh tokens"
                ev.add("fail", reason, cursor, 401)
                body = False
                break
            retryable = r.status in (429, 503)
            if not retryable or attempt == pol["attempts"]:
                status, reason = "failed", f"gave up on page {cursor + 1} after {attempt} attempts ({r.status})"
                ev.add("fail", reason, cursor, r.status)
                body = False
                break
            wait = 0.0
            if pol["backoff"]:
                wait = min(30.0, 1.0 * 2 ** (attempt - 1)) * (0.5 + rng.random() / 2)
            if pol["retry_after"] and r.retry_after:
                wait = max(wait, r.retry_after)
            stats["retries"] += 1
            stats["waited_s"] += wait
            clock.wait(wait)
            label = "rate limited" if r.status == 429 else "provider unavailable"
            hint = f", Retry-After {r.retry_after}s" if r.retry_after else ""
            ev.add("retry", f"{label}{hint}; waited {wait:.1f}s then retried (attempt {attempt + 1})" if wait else
                   f"{label}; retried at once (attempt {attempt + 1}), no wait", cursor, r.status)
        if body is False or body is None:
            break
        counts = store.apply(body["items"], pol["idempotent"])
        for k, v in counts.items():
            stats["applied"][k] += v
        if counts["duplicates_skipped"]:
            ev.add("replay", f"page {cursor + 1} was already stored: {counts['duplicates_skipped']} duplicate rows skipped by (id, version)", cursor)
        elif counts["duplicates_written"]:
            ev.add("duplicates", f"page {cursor + 1}: {counts['duplicates_written']} rows written twice (no key)", cursor)
        if crash_after is not None and cursor == crash_after:
            ev.add("crash", f"worker died after applying page {cursor + 1}, before saving the cursor", cursor)
            status, reason = "crashed", "worker crash before checkpoint"
            break
        cursor = body["next"]
        if pol["checkpoint"]:
            store.cursor = cursor if cursor is not None else 0
            if cursor is not None:
                ev.add("checkpoint", f"cursor saved: next page {cursor + 1}", cursor - 1)
    return {"status": status, "reason": reason, "elapsed_s": round(clock.now - started, 1), **stats,
            "waited_s": round(stats["waited_s"], 1)}


def reconcile(p: Provider, store: Store) -> dict:
    src = {o["id"]: o for o in p.objects}
    have = store.by_id
    missing = sorted(set(src) - set(have))
    stale = [i for i in have if i in src and have[i].get("version", 0) < src[i]["version"]]
    return {"source_objects": len(src), "stored_distinct": len(have), "stored_rows": len(store.rows) or len(have),
            "missing": len(missing), "stale": len(stale),
            "duplicate_rows": max(0, (len(store.rows) or len(have)) - len(have)),
            "coverage_pct": round(100 * len(have) / len(src)), "consistent": not missing and not stale and (len(store.rows) or len(have)) == len(have)}


def execute(connector: str, scenario: str, policy: str) -> dict:
    clock = Clock()
    p = Provider(connector, scenario, clock)
    store = Store()
    ev = Ev(clock)
    rng = random.Random(f"{connector}/{scenario}")
    runs = []
    crash_at = 2 if scenario == "crash" else None
    ev.add("start", f"run 1 ({policy} client) against {CONNECTORS[connector]['name']}: {p.pages} pages")
    runs.append(run_once(p, store, policy, ev, rng, crash_at))
    if runs[0]["status"] == "crashed":
        ev.add("start", f"run 2 ({policy} client): restart after the crash")
        runs.append(run_once(p, store, policy, ev, rng))
    last = runs[-1]
    rec = reconcile(p, store)
    return {"connector": connector, "scenario": scenario, "policy": policy, "events": list(ev), "runs": runs,
            "final": last["status"], "reason": last["reason"], "reconciliation": rec,
            "calls": p.calls, "rejected_429": p.rejected, "pages": p.pages,
            "store": list(store.by_id.values())}
