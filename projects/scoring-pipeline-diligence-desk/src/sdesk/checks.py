"""Data and pipeline checks a technical review runs first. Each finding names its evidence."""
from __future__ import annotations

from collections import Counter, defaultdict

from . import pipeline

CLASSES = ("crash", "duplicates", "bad_values", "zero_followers", "unit_drift", "stale_source", "bot_spike", "late_arrival")


def crash_clusters(rows: list[dict]) -> list[dict]:
    """Run the inherited scorer once per creator and group the real exceptions by signature."""
    sig: dict[str, list[str]] = defaultdict(list)
    for cid, rs in pipeline.group(rows).items():
        try:
            pipeline.raw_fragile(rs)
        except Exception as e:
            where = e.__traceback__.tb_next.tb_lineno if e.__traceback__ and e.__traceback__.tb_next else 0
            sig[f"{type(e).__name__} in raw_fragile (line {where})"].append(cid)
    return [{"signature": k, "creators": sorted(v), "count": len(v)} for k, v in sorted(sig.items(), key=lambda kv: -len(kv[1]))]


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def detect(rows: list[dict]) -> list[dict]:
    """Return one finding per defect class present: {class, creators, count, detail}."""
    out: list[dict] = []
    crashes = crash_clusters(rows)
    if crashes:
        out.append({"class": "crash", "creators": sorted({c for k in crashes for c in k["creators"]}),
                    "count": sum(k["count"] for k in crashes),
                    "detail": "; ".join(f"{k['signature']} x{k['count']}" for k in crashes)})

    seen = Counter((r["creator"], r["day"]) for r in rows)
    dups = {k for k, n in seen.items() if n > 1}
    if dups:
        out.append({"class": "duplicates", "creators": sorted({c for c, _ in dups}), "count": len(dups),
                    "detail": f"{len(dups)} creator-days delivered more than once"})

    bad = [r for r in rows if not _num(r["views"]) or r["views"] < 0 or not _num(r["followers"]) or r["followers"] < 0]
    if bad:
        out.append({"class": "bad_values", "creators": sorted({r["creator"] for r in bad}), "count": len(bad),
                    "detail": "missing or negative counts: " + ", ".join(f"{r['creator']} day {r['day']}" for r in bad[:4])})

    zero = {r["creator"] for r in rows if r["followers"] == 0}
    if zero:
        out.append({"class": "zero_followers", "creators": sorted(zero), "count": sum(1 for r in rows if r["followers"] == 0),
                    "detail": "follower count of 0 (growth ratio divides by it)"})

    by = pipeline.group([r for r in rows if _num(r["views"]) and r["views"] > 0])
    drift, spike = [], []
    for cid, rs in by.items():
        vals = sorted(r["views"] for r in rs)
        ref = vals[int(0.75 * len(vals))]
        med = vals[len(vals) // 2]
        if any(r["source"] == "B" and r["views"] < ref / 300 and r["views"] * 1000 > ref / 3 for r in rs):
            drift.append(cid)
        if any(r["views"] > 10 * med for r in rs):
            spike.append(cid)
    if drift:
        out.append({"class": "unit_drift", "creators": sorted(drift), "count": len(drift),
                    "detail": "source B views fall ~1000x partway through the window (thousands vs units)"})
    if spike:
        out.append({"class": "bot_spike", "creators": sorted(spike), "count": len(spike),
                    "detail": "views above 10x the creator's median: one such creator also stretches every other score under min-max scaling"})

    horizon = max((r["day"] for r in rows), default=0)
    last = {cid: max(r["day"] for r in rs) for cid, rs in pipeline.group(rows).items()}
    stale = sorted(c for c, d in last.items() if horizon - d > 2)
    if stale:
        out.append({"class": "stale_source", "creators": stale, "count": len(stale),
                    "detail": f"no data for the last {horizon - min(last[c] for c in stale)} days, still ranked from old rows"})

    late = [r for r in rows if r["ingested"] - r["day"] > 2]
    if late:
        out.append({"class": "late_arrival", "creators": sorted({r["creator"] for r in late}), "count": len(late),
                    "detail": "rows ingested 4 days after their date and appended out of order; position-based windows read the wrong days"})
    return out


def properties(run, rows: list[dict]) -> list[dict]:
    """Pipeline property tests: bounds, determinism, order independence, duplicate idempotency."""
    res = []

    def check(name: str, ok: bool, note: str) -> None:
        res.append({"name": name, "ok": ok, "note": note})

    base = run(rows)
    if not base["ok"]:
        check("completes on this data", False, base["error"])
        return res
    check("completes on this data", True, "all creators scored")
    sc = base["scores"]
    check("scores stay within 0-100", all(0 <= v <= 100 for v in sc.values()), f"{len(sc)} scores")
    check("same input, same scores", run(rows)["scores"] == sc, "two runs compared")
    shuffled = sorted(rows, key=lambda r: (r["day"] * 7919 + len(r["creator"]) + int(r["creator"][-2:]) * 31) % 97)
    again = run(shuffled)
    check("row order does not change scores", again["ok"] and again["scores"] == sc, "rows re-ordered, scores compared")
    twice = run(rows + [dict(r) for r in rows[-40:]])
    check("re-delivering rows does not change scores", twice["ok"] and twice["scores"] == sc, "last 40 rows delivered twice")
    return res
