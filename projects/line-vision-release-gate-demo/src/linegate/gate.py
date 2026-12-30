"""Compare two sets of inspection results and decide whether the candidate may replace the current model."""

from __future__ import annotations

import csv
import io
import math

COLUMNS = ("part", "condition", "truth", "model", "label", "score", "latency_ms")
MAX_ROWS = 10_000
MIN_SLICE = 10
UNSURE = 0.1


def flagged(row: dict, threshold: float) -> bool:
    return row["score"] >= threshold


def caught(row: dict, threshold: float) -> bool:
    return flagged(row, threshold) and row["label"] == row["truth"]


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def summary(rows, threshold: float, escape_cost: float, reject_cost: float) -> dict:
    defects = [r for r in rows if r["truth"] != "good"]
    good = [r for r in rows if r["truth"] == "good"]
    escaped = sum(not flagged(r, threshold) for r in defects)
    rejected = sum(flagged(r, threshold) for r in good)
    named = sum(caught(r, threshold) for r in defects)
    return {
        "parts": len(rows),
        "defects": len(defects),
        "escaped": escaped,
        "false_rejects": rejected,
        "recall": round((len(defects) - escaped) / len(defects), 3) if defects else None,
        "class_recall": round(named / len(defects), 3) if defects else None,
        "cost_per_10k": round((escaped * escape_cost + rejected * reject_cost) * 10_000 / len(rows), 2),
        "p95_ms": p95([r["latency_ms"] for r in rows]),
    }


def slices(rows, threshold: float) -> dict:
    """Defects found, per defect type and condition."""
    out: dict[tuple[str, str], list[int]] = {}
    for r in rows:
        if r["truth"] == "good":
            continue
        row = out.setdefault((r["truth"], r["condition"]), [0, 0])
        row[0] += caught(r, threshold)
        row[1] += 1
    return out


def best_threshold(rows, escape_cost: float, reject_cost: float) -> float:
    steps = [i / 100 for i in range(5, 96)]
    return min(steps, key=lambda t: summary(rows, t, escape_cost, reject_cost)["cost_per_10k"])


def compare(
    current,
    candidate,
    threshold: float = 0.5,
    budget_ms: float = 25.0,
    max_drop: float = 0.05,
    escape_cost: float = 40.0,
    reject_cost: float = 2.0,
) -> dict:
    ids = {r["part"] for r in current}
    if ids != {r["part"] for r in candidate} or len(ids) != len(current) or len(ids) != len(candidate):
        raise ValueError("both models need exactly one row for the same parts")
    truth = {r["part"]: (r["truth"], r["condition"]) for r in current}
    if any(truth[r["part"]] != (r["truth"], r["condition"]) for r in candidate):
        raise ValueError("truth and condition of a part must be the same for both models")

    before = summary(current, threshold, escape_cost, reject_cost)
    after = summary(candidate, threshold, escape_cost, reject_cost)
    old, new = slices(current, threshold), slices(candidate, threshold)
    table = []
    for key in sorted(old):
        total = old[key][1]
        was, now = old[key][0] / total, new[key][0] / total
        table.append(
            {
                "defect": key[0],
                "condition": key[1],
                "count": total,
                "current": round(was, 3),
                "candidate": round(now, 3),
                "judged": total >= MIN_SLICE,
                "worse": total >= MIN_SLICE and was - now > max_drop + 1e-9,
            }
        )

    reasons = []
    for row in table:
        if row["worse"]:
            reasons.append(
                f"{row['defect']} in {row['condition']}: found {row['current']:.0%} now, "
                f"{row['candidate']:.0%} with the candidate ({row['count']} parts)"
            )
    if after["p95_ms"] > budget_ms:
        reasons.append(f"slowest 5% take {after['p95_ms']} ms or more, over the {budget_ms:g} ms budget")
    if after["cost_per_10k"] > before["cost_per_10k"]:
        reasons.append(
            f"mistakes cost more: {after['cost_per_10k']:,.0f} against {before['cost_per_10k']:,.0f} per 10,000 parts"
        )

    by_part = {r["part"]: r for r in current}
    lost = [
        {
            "part": r["part"],
            "condition": r["condition"],
            "truth": r["truth"],
            "current_score": by_part[r["part"]]["score"],
            "candidate_score": r["score"],
        }
        for r in candidate
        if r["truth"] != "good" and caught(by_part[r["part"]], threshold) and not caught(r, threshold)
    ]
    lost.sort(key=lambda x: x["candidate_score"])

    queue: dict[str, int] = {}
    for r in candidate:
        if abs(r["score"] - threshold) <= UNSURE:
            queue[r["condition"]] = queue.get(r["condition"], 0) + 1

    return {
        "verdict": "HOLD" if reasons else "SHIP",
        "reasons": reasons,
        "current": before,
        "candidate": after,
        "slices": table,
        "lost": lost[:12],
        "lost_total": len(lost),
        "label_queue": dict(sorted(queue.items(), key=lambda kv: -kv[1])),
        "cheapest_threshold": best_threshold(candidate, escape_cost, reject_cost),
        "signal": signal(candidate, threshold),
    }


def signal(rows, threshold: float) -> dict | None:
    """What the line controller would be sent for the first part the candidate flags."""
    for r in rows:
        if flagged(r, threshold):
            unsure = r["score"] - threshold <= UNSURE
            return {
                "part": r["part"],
                "action": "divert to hand check" if unsure else "reject",
                "defect": r["label"],
                "score": r["score"],
                "decided_in_ms": r["latency_ms"],
            }
    return None


def parse_csv(text: str) -> tuple[list[dict], list[dict]]:
    reader = csv.DictReader(io.StringIO(text.strip()))
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")
    out: dict[str, list[dict]] = {"current": [], "candidate": []}
    for line, raw in enumerate(reader, start=2):
        if line > MAX_ROWS + 1:
            raise ValueError(f"more than {MAX_ROWS} rows")
        if any(not (raw[c] or "").strip() for c in COLUMNS):
            raise ValueError(f"line {line}: empty value")
        row = {c: raw[c].strip() for c in COLUMNS}
        model = row.pop("model")
        if model not in out:
            raise ValueError(f"line {line}: model must be current or candidate")
        for name in ("score", "latency_ms"):
            try:
                row[name] = float(row[name])
            except ValueError:
                raise ValueError(f"line {line}: {name} is not a number") from None
            if not math.isfinite(row[name]) or row[name] < 0:
                raise ValueError(f"line {line}: {name} must be 0 or more")
        if row["score"] > 1:
            raise ValueError(f"line {line}: score must be between 0 and 1")
        out[model].append(row)
    if not out["current"] or not out["candidate"]:
        raise ValueError("need rows for both current and candidate")
    return out["current"], out["candidate"]
