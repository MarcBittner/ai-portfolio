"""A tiny deterministic workflow runner and the replay comparison used as the release gate."""
from __future__ import annotations

import hashlib
import json
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

ROUNDING = {"half_even": ROUND_HALF_EVEN, "half_up": ROUND_HALF_UP}
STEPS = {
    "average": ["pull", "clean", "group", "average", "rank", "export"],
    "total": ["pull", "clean", "group", "total", "rank", "export"],
}


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]


def _clean(rows: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out = []
    for r in rows:
        if r["amount_cents"] is None or r["id"] in seen:
            continue
        seen.add(r["id"])
        out.append({"id": r["id"], "region": r["region"].strip(), "amount_cents": r["amount_cents"]})
    return out


def _group(rows: list[dict]) -> dict[str, list[int]]:
    g: dict[str, list[int]] = {}
    for r in rows:
        g.setdefault(r["region"], []).append(r["amount_cents"])
    return {k: sorted(v) for k, v in sorted(g.items())}


def _average(groups: dict[str, list[int]], rounding: str) -> dict[str, int]:
    mode = ROUNDING[rounding]
    return {k: int((Decimal(sum(v)) / Decimal(len(v))).quantize(Decimal(1), rounding=mode)) for k, v in groups.items()}


def _rank(values: dict[str, int]) -> list[list]:
    return [[k, v] for k, v in sorted(values.items(), key=lambda kv: (-kv[1], kv[0]))]


def execute(run: dict, build: dict) -> list[dict]:
    """Run every step; return [{step, hash}] where each hash covers that step's output."""
    out: list[dict] = []
    data = run["rows"]
    for step in STEPS[run["template"]]:
        if step == "pull":
            data = [dict(r) for r in data]
        elif step == "clean":
            data = _clean(data)
        elif step == "group":
            data = _group(data)
        elif step == "average":
            data = _average(data, build["rounding"])
        elif step == "total":
            data = {k: sum(v) for k, v in data.items()}
        elif step == "rank":
            data = _rank(data)
        elif step == "export":
            data = "region,value\n" + "\n".join(f"{k},{v / 100:.2f}" for k, v in data)
        out.append({"step": step, "hash": digest(data)})
    return out


def replay(runs: list[dict], new_build: dict, base_build: dict) -> dict:
    rows = []
    for run in runs:
        base = execute(run, base_build)
        new = execute(run, new_build)
        first = next((n["step"] for b, n in zip(base, new, strict=True) if b["hash"] != n["hash"]), None)
        rows.append({
            "run": run["id"], "tenant": run["tenant"], "name": run["name"],
            "baseline_hash": base[-1]["hash"], "new_hash": new[-1]["hash"],
            "match": first is None, "first_diff_step": first,
            "steps": [{"step": n["step"], "baseline": b["hash"], "new": n["hash"], "match": b["hash"] == n["hash"]} for b, n in zip(base, new, strict=True)],
        })
    bad = [r for r in rows if not r["match"]]
    return {
        "total": len(rows), "matching": len(rows) - len(bad), "passed": not bad,
        "first_diff": {"run": bad[0]["run"], "step": bad[0]["first_diff_step"]} if bad else None,
        "runs": rows,
    }
