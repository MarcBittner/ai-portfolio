"""Release gate for many connectors shipped together: judge each one against the version now live."""

import math
import re
import sys

WINDOW = 30
ALPHA = 0.001
FLOOR = 0.001
MAX_LINES = 200
MAX_CALLS = 10_000_000
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}")

TRAFFIC = {"chat-post": 900, "ticket-create": 600, "file-search": 500, "crm-sync": 420, "calendar-read": 380,
           "email-send": 300, "doc-export": 90, "payroll-export": 40, "expense-post": 60, "badge-provision": 40}
BASE = 0.01

RELEASES = {
    "quiet": {"title": "One small connector breaks", "note": "Ten connectors ship together. The payroll export starts failing one call in three. It is about 1 % of all traffic.", "bad": {"payroll-export": 0.35}},
    "shared": {"title": "Shared code breaks", "note": "A change to the request signing every connector uses. All of them start to fail.", "bad": dict.fromkeys(TRAFFIC, 0.09)},
    "clean": {"title": "A clean release", "note": "Nothing is wrong. The gate should let it through.", "bad": {}},
    "rare": {"title": "A rarely used one breaks", "note": "The badge connector fails every second call, but it is called four times a minute.", "bad": {"badge-provision": 0.5}, "traffic": {"badge-provision": 4}},
}


class BadInput(ValueError):
    pass


def tail(k: int, n: int, p: float) -> float:
    """Chance of k or more failures in n calls when the true failure rate is p."""
    if k <= n * p:
        return 1.0
    if p >= 1:
        return 1.0
    term = math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p))
    total = term
    for i in range(k, n):
        term *= (n - i) / (i + 1) * p / (1 - p)
        total += term
        if term < total * 1e-12:
            break
    return min(total, 1.0)


def judge(rows: list[tuple], margin: float, min_calls: int) -> dict:
    """rows: (name, new_calls, new_failures, live_calls, live_failures). margin is a fraction."""
    out = []
    for name, nc, ne, bc, be in rows:
        new, live = ne / nc if nc else 0.0, be / bc if bc else 0.0
        if nc < min_calls or not bc:
            state = "waiting"
        elif new - live > margin and tail(ne, nc, max(live, FLOOR)) < ALPHA:
            state = "broken"
        else:
            state = "ok"
        out.append({"name": name, "calls": nc, "failures": ne, "new_rate": new, "live_rate": live, "state": state})
    nc, ne, bc, be = (sum(r[i] for r in rows) for i in range(1, 5))
    total_new, total_live = ne / nc if nc else 0.0, be / bc if bc else 0.0
    broken = [r["name"] for r in out if r["state"] == "broken"]
    waiting = [r["name"] for r in out if r["state"] == "waiting"]
    total_trips = bool(nc >= min_calls and bc and total_new - total_live > margin and tail(ne, nc, max(total_live, FLOOR)) < ALPHA)
    stop = bool(broken or total_trips)
    return {
        "verdict": "stop" if stop else "hold" if waiting else "promote",
        "whole": stop and (not broken or 2 * len(broken) > len(out) - len(waiting)),
        "broken": broken,
        "waiting": waiting,
        "total": {"new_rate": total_new, "live_rate": total_live, "trips": total_trips},
        "connectors": sorted(out, key=lambda r: ({"broken": 0, "waiting": 1, "ok": 2}[r["state"]], -r["calls"])),
    }


def counts(release: dict, share: float, minute: int) -> list[tuple]:
    rows, bad = [], release["bad"]
    for name, per_minute in (TRAFFIC | release.get("traffic", {})).items():
        nc = int(per_minute * share * minute)
        bc = int(per_minute * (1 - share) * minute)
        rows.append((name, nc, int(nc * bad.get(name, BASE) + 0.5), bc, int(bc * BASE + 0.5)))
    return rows


def replay(key: str, share: int, margin: float, min_calls: int) -> dict:
    """Minute by minute: when does one total error rate stop the release, and when does a per-connector rule."""
    release = RELEASES[key]
    fraction = share / 100
    total_at = each_at = None
    for minute in range(1, WINDOW + 1):
        result = judge(counts(release, fraction, minute), margin, min_calls)
        if total_at is None and result["total"]["trips"]:
            total_at = minute
        if each_at is None and result["broken"]:
            each_at = minute
        if each_at:
            break
    if total_at is None:
        total_at = next((m for m in range(1, WINDOW + 1) if judge(counts(release, fraction, m), margin, min_calls)["total"]["trips"]), None)
    result = judge(counts(release, fraction, each_at or WINDOW), margin, min_calls)
    extra = {n: int((TRAFFIC | release.get("traffic", {}))[n] * 60 * (rate - BASE) + 0.5) for n, rate in release["bad"].items()}
    return {
        **result,
        "minute": each_at or WINDOW,
        "total_minute": total_at,
        "each_minute": each_at,
        "extra_failures_per_hour": sum(extra.values()),
        "kept": 0 if result["whole"] else len(TRAFFIC) - len(result["broken"]),
        "note": note(result, each_at or WINDOW, share),
        "flags": flags(result),
    }


def note(result: dict, minute: int | None, share: int | None) -> str:
    where = f" at minute {minute} with {share} % of traffic on the new version" if minute else ""
    lines = [f"Release gate: {result['verdict'].upper()}{where}."]
    for r in result["connectors"]:
        if r["state"] == "broken":
            lines.append(f"- {r['name']}: {r['failures']} of {r['calls']} calls failed ({r['new_rate']:.1%}), live version {r['live_rate']:.1%}.")
    if result["waiting"]:
        lines.append(f"- Not enough calls to judge: {', '.join(result['waiting'])}.")
    if result["whole"]:
        lines.append("Action: roll the whole release back.")
    elif result["broken"]:
        lines.append("Action: turn the new version off for the connectors above; the others carry on.")
    elif result["verdict"] == "hold":
        lines.append("Action: keep the share where it is, or send test calls to the quiet connectors.")
    else:
        lines.append("Action: widen the release.")
    return "\n".join(lines)


def flags(result: dict) -> str:
    states = {"broken": "live", "waiting": "canary", "ok": "new"}
    return "\n".join(["# version each connector runs"] + [f"{r['name']}: {'live' if result['whole'] else states[r['state']]}" for r in sorted(result["connectors"], key=lambda r: r["name"])])


def parse(text: str) -> list[tuple]:
    rows, seen = [], set()
    fields = ("new_calls", "new_failures", "live_calls", "live_failures")
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#") or line.lower().startswith("connector,"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 5:
            raise BadInput(f"line {number}: need 5 values (connector,{','.join(fields)}), found {len(parts)}")
        name = parts[0]
        if not NAME.fullmatch(name):
            raise BadInput(f"line {number}, connector: use letters, digits, dot, dash or underscore (60 at most)")
        if name in seen:
            raise BadInput(f"line {number}, connector: {name} is listed twice")
        seen.add(name)
        values = []
        for field, part in zip(fields, parts[1:], strict=True):
            if not (part.isascii() and part.isdigit() and len(part) <= 8 and int(part) <= MAX_CALLS):
                raise BadInput(f"line {number}, {field}: whole number from 0 to {MAX_CALLS} expected")
            values.append(int(part))
        for i, side in ((0, "new"), (2, "live")):
            if values[i + 1] > values[i]:
                raise BadInput(f"line {number}, {side}_failures: more failures than {side}_calls")
        rows.append((name, *values))
        if len(rows) > MAX_LINES:
            raise BadInput(f"at most {MAX_LINES} connectors")
    if not rows:
        raise BadInput("no connector lines found")
    return rows


def main(argv: list[str]) -> int:
    """python -m relcanary.gate counts.csv [margin_percent] [min_calls]; exit 0 promote, 1 stop, 2 hold or unreadable."""
    try:
        with open(argv[0], encoding="utf-8") as handle:
            rows = parse(handle.read())
        margin = float(argv[1]) / 100 if len(argv) > 1 else 0.02
        min_calls = int(argv[2]) if len(argv) > 2 else 50
    except (IndexError, OSError, ValueError) as exc:
        print(f"gate: {exc}", file=sys.stderr)
        return 2
    result = judge(rows, margin, min_calls)
    print(note(result, None, None))
    return {"promote": 0, "stop": 1, "hold": 2}[result["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
