"""Root-cause search: which slice of the event dimensions explains the bad sessions."""

from itertools import combinations

from playback_triage.events import DEPLOYS, DIMS, HOUR

SLOW_TTFF_MS = 2500
REBUFFER_MS = 1000
MIN_N = 25
MIN_RATE = 0.4
MAX_DIMS = 3


def bad_kind(e: dict) -> str | None:
    if e.get("error"):
        return "error"
    if e["ttff_ms"] > SLOW_TTFF_MS:
        return "slow_first_frame"
    if e["rebuffer_ms"] > REBUFFER_MS:
        return "rebuffering"
    return None


def pct(values: list[int], q: float) -> int:
    if not values:
        return 0
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))]


def _slices(rows: list[dict]) -> dict[tuple, list[int]]:
    out: dict[tuple, list[int]] = {}
    for i, e in enumerate(rows):
        for k in range(1, MAX_DIMS + 1):
            for dims in combinations(DIMS, k):
                out.setdefault(tuple((d, e[d]) for d in dims), []).append(i)
    return out


def _suspect(sl: dict, since: int) -> dict | None:
    for d in DEPLOYS:
        shared = [k for k in d["dims"] if k in sl]
        if shared and all(sl[k] == d["dims"][k] for k in shared) and d["ts"] <= since + HOUR:
            return d
    return None


def _remedy(customers: list[str]) -> dict:
    if len(customers) >= 2:
        return {"class": "durable", "why": f"hits {len(customers)} customers, so the cause is in the SDK or delivery "
                "stack, not in one integration; add a release gate so it cannot ship again"}
    return {"class": "focused", "why": "one customer's configuration; ship the config fix now, then add capability "
            "negotiation so the player never selects a codec it cannot decode"}


def find_incidents(rows: list[dict]) -> list[dict]:
    kinds = [bad_kind(e) for e in rows]
    total_bad = sum(k is not None for k in kinds)
    remaining = {i for i, k in enumerate(kinds) if k}
    slices = _slices(rows)
    out = []
    while len(remaining) > max(5, 0.05 * total_bad):
        best = None
        for sl, idx in slices.items():
            n = len(idx)
            if n < MIN_N:
                continue
            hit = sum(i in remaining for i in idx)
            rate = sum(kinds[i] is not None for i in idx) / n
            if rate < MIN_RATE or hit == 0:
                continue
            key = (hit * rate, -len(sl))
            if best is None or key > best[0]:
                best = (key, sl, idx, hit, rate)
        if best is None:
            break
        _, sl, idx, hit, rate = best
        inside = set(idx)
        rest = [i for i in range(len(rows)) if i not in inside]
        rest_rate = sum(kinds[i] is not None for i in rest) / max(1, len(rest))
        bads = [i for i in idx if kinds[i]]
        kind = max({kinds[i] for i in bads}, key=lambda k: sum(kinds[i] == k for i in bads))
        since = min(rows[i]["ts"] for i in bads if kinds[i] == kind) // HOUR * HOUR
        sld = dict(sl)
        customers = sorted({rows[i]["customer"] for i in bads})
        out.append({
            "slice": sld,
            "kind": kind,
            "events": len(idx),
            "bad": len(bads),
            "bad_rate": round(rate, 3),
            "bad_rate_elsewhere": round(rest_rate, 3),
            "p95_ttff_ms": pct([rows[i]["ttff_ms"] for i in idx], 0.95),
            "median_ttff_ms_elsewhere": pct([rows[i]["ttff_ms"] for i in rest], 0.5),
            "p95_rebuffer_ms": pct([rows[i]["rebuffer_ms"] for i in idx], 0.95),
            "median_rebuffer_ms_elsewhere": pct([rows[i]["rebuffer_ms"] for i in rest], 0.5),
            "error_codes": sorted({rows[i]["error"] for i in bads if rows[i].get("error") and kind == "error"}),
            "customers": customers,
            "since": since,
            "suspect_change": _suspect(sld, since),
            "remedy": _remedy(customers),
            "explains": round(hit / total_bad, 3),
            "sample_ids": [rows[i]["id"] for i in bads[:5]],
        })
        remaining -= inside
    out.sort(key=lambda x: -x["bad"])
    for n, inc in enumerate(out, 1):
        inc["id"] = f"INC-{n}"
    return out


def describe(inc: dict) -> str:
    sl = ", ".join(f"{k}={v}" for k, v in inc["slice"].items())
    return (f"Slice {sl}: {inc['bad']} of {inc['events']} playback sessions bad ({inc['kind'].replace('_', ' ')}), "
            f"versus {inc['bad_rate_elsewhere']:.0%} elsewhere. p95 first frame {inc['p95_ttff_ms']} ms "
            f"(typical {inc['median_ttff_ms_elsewhere']}), p95 rebuffer {inc['p95_rebuffer_ms']} ms "
            f"(typical {inc['median_rebuffer_ms_elsewhere']}). "
            + (f"Errors: {', '.join(inc['error_codes'])}. " if inc["error_codes"] else "")
            + (f"Started after: {inc['suspect_change']['what']}. " if inc["suspect_change"] else ""))
