"""The rules: alert windows, where trouble starts, and whether a release may go.

The window lengths and burn rates are the table in the public SRE workbook chapter on alerting.
MIN_FAILED, the origin test and the three release checks are this project's own choices.
"""
from collections import Counter

from .records import BUCKET, HalfHour
from .services import ENTRY, FAILED, SERVICES, is_bad

WINDOWS = {"5m": 1, "30m": 6, "1h": 12, "6h": 72, "3d": 864}  # length in five-minute totals
PAIRS = [("1h", "5m", 14.4, "page"), ("6h", "30m", 6.0, "page"), ("3d", "6h", 1.0, "ticket")]
MIN_FAILED = 20  # fewer failed requests than this in the long window wake nobody
# A page also needs the last 5 minutes to be failing faster than the promise allows, so that
# something already over does not wake anyone through the 30 minute window.
STILL_HAPPENING = 1.0
TRIED_WITHIN_DAYS = 30
MIN_OWN_BAD = 5
MIN_RISE = 0.004


def _sum(buckets: list, length: int) -> tuple:
    part = buckets[-length:]
    return sum(t for t, _ in part), sum(b for _, b in part)


def _service(name: str, data: HalfHour) -> dict:
    spec, buckets = SERVICES[name], data.history[name]
    allowance = 1 - spec["target"]
    windows = {}
    for key, length in WINDOWS.items():
        total, bad = _sum(buckets, length)
        windows[key] = {"requests": total, "bad": bad, "burn": (bad / total / allowance) if total else 0.0}
    pairs = []
    for long, short, threshold, severity in PAIRS:
        long_burn, short_burn = windows[long]["burn"], windows[short]["burn"]
        pairs.append({
            "long": long, "short": short, "threshold": threshold, "severity": severity,
            "long_burn": long_burn, "short_burn": short_burn, "long_bad": windows[long]["bad"],
            "fires": (long_burn > threshold and short_burn > threshold and windows[long]["bad"] >= MIN_FAILED
                      and (severity == "ticket" or windows["5m"]["burn"] > STILL_HAPPENING)),
        })
    total, bad = _sum(buckets, len(buckets))
    allowed = allowance * total
    left = allowed - bad
    per_hour = _sum(buckets, 3)[1] * 4
    minutes: Counter = Counter()
    for r in data.records:
        if r.service == name:
            minutes[int(r.at // 60)] += is_bad(name, r.status, r.ms)
    mine = [r for r in data.records if r.service == name]
    return {
        "name": name, "windows": windows, "pairs": pairs,
        "paging": any(p["fires"] for p in pairs if p["severity"] == "page"),
        "ticket": any(p["fires"] for p in pairs if p["severity"] == "ticket"),
        "requests_30d": total, "bad_30d": bad, "allowed": allowed, "left": left,
        "bad_per_hour": per_hour,
        "hours_left": 0.0 if left <= 0 else (left / per_hour if per_hour else None),
        "requests_now": len(mine), "bad_now": sum(is_bad(name, r.status, r.ms) for r in mine),
        "worst_minute_bad": max(minutes.values(), default=0),
    }


def _own(records: list) -> list:
    """For each record: the time spent in the service itself, and whether a called service failed."""
    inside: Counter = Counter()
    below = set()
    for r in records:
        if r.parent:
            inside[r.parent] += r.ms
            if r.status >= FAILED:
                below.add(r.parent)
    return [(r, max(0, r.ms - inside[r.span]), r.span in below) for r in records]


def _origin(data: HalfHour) -> tuple:
    """The service whose own failures and own slowness rose most against the week before."""
    now, before = _own(data.records), _own(data.week_before)
    rows, own_bad = [], {}
    for name in SERVICES:
        then = [x for x in before if x[0].service == name]
        times = sorted(own for _, own, _ in then)
        slow_over = times[int(0.99 * (len(times) - 1))] if times else SERVICES[name]["limit_ms"]
        # With a handful of requests the slowest one is no measure of "slow".
        slow_over = max(slow_over, 3 * SERVICES[name]["own_ms"])

        def bad(r, own, below, slow_over=slow_over):
            return (r.status >= FAILED and not below) or own > slow_over

        mine = [r for r, own, below in now if r.service == name and bad(r, own, below)]
        count = sum(1 for x in now if x[0].service == name)
        share = len(mine) / count if count else 0.0
        was = sum(bad(*x) for x in then) / len(then) if then else 0.0
        own_bad[name] = mine
        rows.append({"name": name, "own_bad": len(mine), "requests": count, "share": share,
                     "share_before": was, "slow_over_ms": slow_over})
    risen = [r for r in rows if r["own_bad"] >= MIN_OWN_BAD and r["share"] - r["share_before"] >= MIN_RISE]
    origin = max(risen, key=lambda r: r["share"] - r["share_before"])["name"] if risen else None
    return origin, rows, own_bad.get(origin, [])


def _path(data: HalfHour, own_bad: list) -> tuple:
    """The most common call chain from the portal down to the bad requests, and one example."""
    by_span = {r.span: r for r in data.records}
    chains: Counter = Counter()
    example: dict = {}
    for r in own_bad:
        chain = [r]
        while chain[0].parent:
            chain.insert(0, by_span[chain[0].parent])
        names = tuple(c.service for c in chain)
        chains[names] += 1
        if names not in example or (chain[0].status >= FAILED > example[names][0].status):
            example[names] = chain
    if not chains:
        return [], []
    names = chains.most_common(1)[0][0]
    return list(names), example[names]


def analyse(data: HalfHour) -> dict:
    services = [_service(name, data) for name in SERVICES]
    origin, own_rows, own_bad = _origin(data)
    path, example = _path(data, own_bad)
    paging = [s for s in services if s["paging"]]

    def nearest(s):
        return (s["hours_left"] if s["hours_left"] is not None else float("inf"), -s["windows"]["1h"]["burn"])

    at_risk = paging or [s for s in services if s["ticket"]]
    # Lead with the promise advisors feel: the first one at risk on the way down from the portal.
    felt = [s for name in path[1:] for s in at_risk if s["name"] == name]
    head = felt[0] if felt else min(at_risk or services, key=nearest)
    return {
        "incident": bool(paging),
        "ticket": not paging and any(s["ticket"] for s in services),
        "headline": head["name"],
        "paging": [s["name"] for s in paging],
        "origin": origin, "path": path, "example": example, "own_bad": own_bad, "own": own_rows,
        "portal_sees": next(s for s in services if s["name"] == ENTRY)["bad_now"],
        "lines": len(data.records),
        "services": services,
    }


def release(result: dict, name: str, rehearsed: bool, on_duty: bool) -> dict:
    """Three checks. `rehearsed` and `on_duty` are what the visitor has just mended."""
    spec = SERVICES[name]
    state = next(s for s in result["services"] if s["name"] == name)
    tried = spec["tried_days"]
    hours = state["hours_left"]
    left_words = f"{hours:.1f}" if hours is not None and hours < 10 else f"{hours or 0:.0f}"
    if state["left"] <= 0:
        allowance = "This month's allowance of failures for this service is used up."
    elif state["paging"]:
        allowance = (f"It is being used up fast right now ({left_words} hours left)."
                     if hours is not None else "It is being used up fast right now.")
    else:
        share = 100 * state["left"] / state["allowed"]
        allowance = f"{share:.0f} of every 100 allowed failures are still unused, and nothing is using them up fast."
    back_ok = rehearsed or (tried is not None and tried <= TRIED_WITHIN_DAYS)
    if rehearsed:
        back = "Tried today."
    elif tried is None:
        back = "Going back to the old version has never been tried."
    else:
        back = f"Last tried {tried} days ago; it counts for {TRIED_WITHIN_DAYS} days."
    duty_ok = on_duty or spec["on_duty"]
    checks = [
        {"key": "allowance", "title": "Allowance left", "ok": state["left"] > 0 and not state["paging"],
         "why": allowance, "mend": None},
        {"key": "rehearsed", "title": "Way back tried", "ok": back_ok, "why": back,
         "mend": None if back_ok else "Try the way back now"},
        {"key": "on_duty", "title": "Someone on duty tonight", "ok": duty_ok,
         "why": f"{spec['owner']} has someone on duty." if duty_ok else f"Nobody in the {spec['owner']} is on duty.",
         "mend": None if duty_ok else "Put someone on duty"},
    ]
    return {"service": name, "allowed": all(c["ok"] for c in checks), "checks": checks}


__all__ = ["BUCKET", "MIN_FAILED", "PAIRS", "analyse", "is_bad", "release"]
