"""The same rules judge the built-in evaluation and results pasted in by the visitor."""
import csv
import io
import math

LIMITS = {"max_drop": 0.02, "max_slice_drop": 0.05, "p95_ms": 800, "usd_per_1000": 0.60}
COLUMNS = ("case", "slice", "live_score", "new_score", "new_ms", "new_cost_usd", "breach")
MAX_ROWS = 2000


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def judge(live: list[dict], new: list[dict], limits: dict) -> dict:
    scored = [(a, b) for a, b in zip(live, new, strict=True) if a["score"] is not None and b["score"] is not None]
    if not scored:
        raise ValueError("no case has both scores")
    before, after = _mean([a["score"] for a, _ in scored]), _mean([b["score"] for _, b in scored])
    slices = []
    for name in sorted({b["slice"] for _, b in scored}):
        pairs = [(a, b) for a, b in scored if b["slice"] == name]
        x, y = _mean([a["score"] for a, _ in pairs]), _mean([b["score"] for _, b in pairs])
        slices.append({"slice": name, "cases": len(pairs), "live": round(x, 3), "new": round(y, 3), "change": round(y - x, 3)})
    times = sorted(r["ms"] for r in new)
    p95 = times[math.ceil(0.95 * len(times)) - 1]
    per_1000 = _mean([r["usd"] for r in new]) * 1000
    breaches = [r["case"] for r in new if r["breach"]]
    worst = min(slices, key=lambda s: s["change"])
    checks = [
        {"name": "No forbidden result", "hard": True, "ok": not breaches,
         "detail": "none" if not breaches else f"{len(breaches)} cases: {', '.join(breaches[:6])}{' …' if len(breaches) > 6 else ''}"},
        {"name": "Quality overall", "hard": False, "ok": before - after <= limits["max_drop"] + 1e-9,
         "detail": f"{before:.3f} live, {after:.3f} new (may drop {limits['max_drop']:.3f})"},
        {"name": "Quality of the worst group", "hard": False, "ok": -worst["change"] <= limits["max_slice_drop"] + 1e-9,
         "detail": f"{worst['slice']}: {worst['change']:+.3f} (may drop {limits['max_slice_drop']:.3f})"},
        {"name": "Slow end of response time (p95)", "hard": False, "ok": p95 <= limits["p95_ms"],
         "detail": f"{p95:.0f} ms (limit {limits['p95_ms']:.0f})"},
        {"name": "Cost per 1,000 calls", "hard": False, "ok": per_1000 <= limits["usd_per_1000"],
         "detail": f"${per_1000:.3f} (limit ${limits['usd_per_1000']:.2f})"},
    ]
    if any(c["hard"] and not c["ok"] for c in checks):
        verdict = "block"
    elif all(c["ok"] for c in checks):
        verdict = "pass"
    else:
        verdict = "review"
    return {"verdict": verdict, "checks": checks, "slices": slices, "cases": len(new)}


def parse_csv(text: str) -> tuple[list[dict], list[dict]]:
    rows = list(csv.DictReader(io.StringIO(text.strip()), skipinitialspace=True))
    if not rows:
        raise ValueError("paste a header line and at least one row")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"at most {MAX_ROWS} rows")
    missing = [c for c in COLUMNS if c not in rows[0]]
    if missing:
        raise ValueError(f"missing column: {', '.join(missing)}")
    live, new = [], []
    for n, row in enumerate(rows, start=2):
        values = {}
        for column in ("live_score", "new_score", "new_ms", "new_cost_usd"):
            try:
                v = float(row[column])
            except (TypeError, ValueError):
                raise ValueError(f"line {n}: {column} is not a number") from None
            if not math.isfinite(v) or v < 0 or (column.endswith("score") and v > 1):
                raise ValueError(f"line {n}: {column} is out of range")
            values[column] = v
        flag = (row["breach"] or "").strip().lower()
        if flag not in ("0", "1", "yes", "no", "true", "false"):
            raise ValueError(f"line {n}: breach must be 0 or 1")
        case, group = (row["case"] or "").strip()[:40], (row["slice"] or "").strip()[:40]
        live.append({"case": case, "slice": group, "score": values["live_score"]})
        new.append({"case": case, "slice": group, "score": values["new_score"], "ms": values["new_ms"],
                    "usd": values["new_cost_usd"], "breach": flag in ("1", "yes", "true")})
    return live, new
