"""Runs a proposed fix against a copy of the data. It passes only if the answer is unchanged and the slow requests get fast."""

from __future__ import annotations

from . import api_under_test as app
from . import db, slo


def _ms(trace: dict, kind: str) -> float:
    return sum(s["ms"] for s in trace["spans"] if s["kind"] == kind)


def try_fix(sc: app.Scenario, trace: dict, fix: str) -> dict:
    before = trace["ms"]
    after, same, detail = before, True, []
    reads = [s for s in trace["spans"] if s.get("sql") == app.RANGE_SQL and s["params"]]
    if fix == "add_index":
        if not reads:
            return _result(before, before, True, ["The trades read in this request is already fast. An index changes nothing."])
        live = db.shared(sc.time_index)
        copy = db.scratch(live)
        if not sc.time_index:
            copy.execute(db.TIME_INDEX)
        params = tuple(reads[0]["params"])
        old_rows, old_steps = db.run(live, app.RANGE_SQL, params)
        new_rows, new_steps = db.run(copy, app.RANGE_SQL, params)
        same = old_rows == new_rows
        after = before - reads[0]["ms"] + app.MS_ROUND_TRIP + new_steps * app.MS_PER_STEP
        detail = [f"VM steps {old_steps:,} → {new_steps:,}", *[f"new plan: {line}" for line in db.plan(copy, app.RANGE_SQL, params)],
                  f"{len(new_rows)} rows, {'identical' if same else 'DIFFERENT'}"]
        copy.close()
    elif fix == "batch_lookup":
        lookups = [s for s in trace["spans"] if s.get("sql") == app.LOOKUP_SQL]
        if len(lookups) < 2:
            return _result(before, before, True, ["This request runs one lookup. There is nothing to batch."])
        con = db.shared(sc.time_index)
        symbols = tuple(s["params"][0] for s in lookups)
        one_by_one = sorted(row for symbol in symbols for row in db.run(con, app.LOOKUP_SQL, (symbol,))[0])
        batched, steps = db.run(con, app.BATCH_SQL.format(",".join("?" * len(symbols))), symbols)
        same = sorted(batched) == one_by_one
        after = before - sum(s["ms"] for s in lookups) + app.MS_ROUND_TRIP + steps * app.MS_PER_STEP
        detail = [f"{len(lookups)} queries → 1", f"{len(batched)} instruments, {'identical' if same else 'DIFFERENT'}"]
    elif fix == "paginate":
        if trace["rows"] <= 500 or not reads:
            return _result(before, before, True, [f"The response is {trace['rows']} rows, already under one page."])
        con = db.shared(sc.time_index)
        instrument, start, end = reads[0]["params"]
        whole, _ = db.run(con, app.RANGE_SQL, (instrument, start, end))
        pages, cursor = [], start
        while True:
            page, _ = db.run(con, app.RANGE_SQL + " LIMIT 500", (instrument, cursor, end))
            if not page:
                break
            pages.append(page)
            cursor = page[-1][0] + 1
        same = [r for p in pages for r in p] == whole
        after = before - _ms(trace, "encode") * (1 - len(pages[0]) / len(whole))
        detail = [f"{len(whole):,} rows in {len(pages)} pages, {'identical when joined' if same else 'DIFFERENT'}", "time shown is per page"]
    else:
        if _ms(trace, "send") < 100:
            return _result(before, before, True, ["Sending is already fast on this host. Draining it only removes capacity."])
        after = before - _ms(trace, "send") + 8.0
        detail = ["Simulated: the same request sent from a healthy host."]
    return _result(before, after, same, detail)


def _result(before: float, after: float, same: bool, detail: list[str]) -> dict:
    passed = same and before > slo.THRESHOLD_MS and after <= slo.THRESHOLD_MS
    return {"passed": passed, "before_ms": round(before, 1), "after_ms": round(after, 1), "same_answer": same, "detail": detail,
            "verdict": ("Passes: same answer, back under 250 ms." if passed
                        else "Rejected: the request does not get back under 250 ms with the same answer.")}
