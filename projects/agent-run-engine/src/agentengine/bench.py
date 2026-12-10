"""Measurements against the running database: claim races, claim query cost and tenant fairness."""

from __future__ import annotations

import threading
import time

from pymongo import ASCENDING, ReturnDocument


def race(db, workers: int = 16, runs: int = 300, atomic: bool = True) -> dict:
    """Many workers fight for the same queue. Counts runs handed to more than one worker."""
    col = db.bench_race
    col.drop()
    col.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    col.insert_many({"_id": i, "status": "queued", "created_at": i} for i in range(runs))
    claims: list[int] = []

    def work():
        while True:
            if atomic:
                doc = col.find_one_and_update(
                    {"status": "queued"}, {"$set": {"status": "running"}},
                    sort=[("created_at", ASCENDING)], return_document=ReturnDocument.AFTER)
            else:
                doc = col.find_one({"status": "queued"}, sort=[("created_at", ASCENDING)])
                if doc:
                    time.sleep(0.001)
                    col.update_one({"_id": doc["_id"]}, {"$set": {"status": "running"}})
            if not doc:
                return
            claims.append(doc["_id"])

    started = time.perf_counter()
    threads = [threading.Thread(target=work) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    seconds = time.perf_counter() - started
    return {
        "method": "findOneAndUpdate" if atomic else "find, then update",
        "workers": workers, "runs": runs, "claims": len(claims),
        "double_claims": len(claims) - len(set(claims)),
        "claims_per_s": round(len(claims) / seconds),
    }


def claim_cost(db, history: int = 20000, queued: int = 200) -> dict:
    """The claim query over a queue full of finished runs, before and after the compound index."""
    col = db.bench_cost
    col.drop()
    col.insert_many(
        {"_id": i, "status": "done" if i < history else "queued", "created_at": i} for i in range(history + queued))
    out = []
    for label in ("no index", "index {status: 1, created_at: 1}"):
        if label != "no index":
            col.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
        stats = col.find({"status": "queued"}).sort("created_at", ASCENDING).limit(1).explain()["executionStats"]
        timings = []
        for _ in range(40):
            t0 = time.perf_counter()
            col.find_one_and_update({"status": "queued"}, {"$set": {"touched": True}},
                                    sort=[("created_at", ASCENDING)])
            timings.append((time.perf_counter() - t0) * 1000)
        timings.sort()
        out.append({"plan": label, "docs_examined": stats["totalDocsExamined"],
                    "p50_ms": round(timings[20], 2), "p95_ms": round(timings[37], 2)})
    col.drop()
    return {"finished_runs": history, "queued_runs": queued, "results": out}


def fairness(db, workers: int = 4, noisy: int = 80, quiet: int = 4, cap: int = 2) -> dict:
    """One tenant floods the queue just before another submits. Time is counted in ticks, one run per tick."""
    col = db.bench_fair
    results = []
    for label, limit in (("oldest first", None), (f"at most {cap} running per tenant while others wait", cap)):
        col.drop()
        col.create_index([("status", ASCENDING), ("tenant", ASCENDING), ("created_at", ASCENDING)])
        col.insert_many(
            {"_id": i, "tenant": "noisy" if i < noisy else "quiet", "status": "queued", "created_at": i}
            for i in range(noisy + quiet))
        waits: dict[str, list[int]] = {"noisy": [], "quiet": []}
        tick = 0
        while col.count_documents({"status": "queued"}):
            running: dict[str, int] = {}
            for _ in range(workers):
                full = [t for t, n in running.items() if limit and n >= limit]
                doc = col.find_one_and_update(
                    {"status": "queued", "tenant": {"$nin": full}}, {"$set": {"status": "done"}},
                    sort=[("created_at", ASCENDING)])
                # with nobody else waiting, an idle worker is worse than going over the cap
                doc = doc or col.find_one_and_update(
                    {"status": "queued"}, {"$set": {"status": "done"}}, sort=[("created_at", ASCENDING)])
                if not doc:
                    break
                running[doc["tenant"]] = running.get(doc["tenant"], 0) + 1
                waits[doc["tenant"]].append(tick)
            tick += 1
        results.append({"policy": label, "quiet_last_wait_ticks": max(waits["quiet"]),
                        "noisy_last_wait_ticks": max(waits["noisy"]), "total_ticks": tick})
    col.drop()
    return {"workers": workers, "noisy_runs": noisy, "quiet_runs": quiet, "results": results}
