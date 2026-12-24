"""One rehearsal: a burst of notices, the faults, and what every customer's phone got."""
from collections import defaultdict
from dataclasses import asdict, replace

from .provider import Faults, Loop, Provider
from .relay import Options, Relay

ORDERS, BURST, DEADLINE = 400, 40, 120
WAITS = (15, 30, 45, 60, 75, 90, 105, 120, 180)
SECRET = "rehearsal-only"
FORGED = 3
TARGETS = {"twice": 1.5, "nothing": 0.0, "late": 1.5}  # the most that sign-off accepts, in % of customers

CAUSES = {
    "retry": ("The request timed out, but the provider had taken it. The retry made a second message.", "same_key"),
    "repeat": ("The same \"failed\" callback came twice, and each one sent an SMS.", "once_forward"),
    "backwards": ("An old \"sent\" callback overwrote \"delivered\", so the SMS went out as well.", "once_forward"),
    "receipt": ("The message had arrived, but its receipt was late or lost, so the SMS went out as well.", "cancel_first"),
    "crossed": ("The rich message was still waiting for the phone. It arrived besides the SMS.", "cancel_first"),
    "cancel failed": ("The message was cancelled and arrived all the same. Some do.", "fallback_after"),
    "gave up": ("The provider said \"too many requests\", and the app gave up after four quick tries.", "honour_wait"),
    "forged": ("A forged callback said \"delivered\", so no SMS was sent.", "signed_only"),
    "unreachable": ("The number takes neither message. The provider said so.", None),
    "phone off": ("The phone was switched off. Nothing gets there sooner.", None),
    "waited": ("The SMS went out only after the fallback wait.", "fallback_after"),
    "queue": ("The provider was busy, and the notice waited its turn.", None),
    "other": ("No single event explains this one. Read the trace.", None),
}


def simulate(options: Options, faults: Faults, orders: int = ORDERS) -> dict[str, list[dict]]:
    loop, log = Loop(), defaultdict(list)

    def write(ref: str, who: str, what: str, **more) -> None:
        log[ref].append({"at": round(loop.now, 1), "who": who, "what": what, **more})

    provider = Provider(faults, loop, write, SECRET)
    relay = Relay(options, loop, provider, write, SECRET)
    provider.webhook = relay.callback
    refs = [f"D-{1000 + i}" for i in range(orders)]
    for i, ref in enumerate(refs):
        loop.after(i / BURST, lambda r=ref: relay.submit(r))
    targets = [r for r in refs if provider.phone(r)["kind"] == "no rich"][:FORGED]

    def forge(ref: str) -> None:
        order = relay.orders[ref]
        if order.message and order.status != "failed" and order.channel == "rich":
            provider.forge(order.message)
    for ref in targets:
        for s in range(2, 60, 2):
            loop.after(refs.index(ref) / BURST + s, lambda r=ref: forge(r) if not any(e["what"] == "forged callback" for e in log[r]) else None)
    loop.run()
    return {r: log[r] for r in refs}


def judge(events: list[dict]) -> dict:
    """What one customer got, and the first cause in the trace that explains it."""
    start = events[0]["at"]
    arrived = [e for e in events if e["what"] == "arrived"]
    fallback = next((e for e in events if e["what"] == "fallback"), None)
    seen = {e["what"] for e in events}
    if len(arrived) > 1:
        channels = [e["channel"] for e in arrived]
        rich = next((e for e in arrived if e["channel"] == "rich"), None)
        if len(set(channels)) < len(channels):
            cause = "repeat" if sum(e["what"] == "fallback" for e in events) > 1 else "retry"
        elif any(e["what"] == "status" and e["status"] in ("delivered", "read") and e["at"] <= fallback["at"] for e in events):
            cause = "backwards"
        elif any(e["what"] == "cancel answer" and e["state"] == "cancelled" for e in events):
            cause = "cancel failed"
        else:
            cause = "receipt" if rich["at"] <= fallback["at"] else "crossed"
        return {"outcome": "twice", "cause": cause, "after": round(arrived[0]["at"] - start, 1), "copies": len(arrived)}
    if not arrived:
        if any(e["what"] == "gave up" and e["code"] == 429 for e in events):
            cause = "gave up"
        elif "forged callback" in seen and not fallback:
            cause = "forged"
        else:
            failed = {e["message"][0] for e in events if e["what"] == "callback" and e["status"] == "failed"}
            cause = "unreachable" if failed == {"R", "S"} else "other"
        return {"outcome": "unreachable" if cause == "unreachable" else "nothing", "cause": cause, "after": None, "copies": 0}
    after = round(arrived[0]["at"] - start, 1)
    if after <= DEADLINE:
        return {"outcome": "ok", "cause": None, "after": after, "copies": 1}
    accepted = next(e for e in events if e["what"] == "accepted" and e["message"] == arrived[0]["message"])
    travel = arrived[0]["at"] - accepted["at"]
    cause = "phone off" if travel > 60 else "waited" if fallback and fallback["why"] == "no delivery receipt" else "queue"
    return {"outcome": "late", "cause": cause, "after": after, "copies": 1}


def score(results: dict[str, dict], targets: dict[str, float]) -> dict:
    n = len(results)
    count = {k: sum(r["outcome"] == k for r in results.values()) for k in ("ok", "twice", "nothing", "late", "unreachable")}
    checks = [{"id": k, "count": count[k], "share": round(count[k] * 100 / n, 2), "limit": limit, "ok": count[k] * 100 / n <= limit}
              for k, limit in targets.items()]
    return {"count": count, "checks": checks, "go": all(c["ok"] for c in checks)}


def rehearse(options: Options, faults: Faults, targets: dict[str, float] = TARGETS) -> dict:
    logs = simulate(options, faults)
    results = {ref: judge(e) for ref, e in logs.items()}
    groups = defaultdict(list)
    for ref, r in results.items():
        if r["cause"]:
            groups[(r["outcome"], r["cause"])].append(ref)
    order = ["twice", "nothing", "late", "unreachable"]
    causes = [{"outcome": o, "cause": c, "text": CAUSES[c][0], "fix": CAUSES[c][1] if o != "unreachable" else None, "refs": refs}
              for (o, c), refs in sorted(groups.items(), key=lambda g: (order.index(g[0][0]), -len(g[1])))]
    fallbacks = sum(any(e["what"] == "fallback" for e in log) for log in logs.values())
    calls = sum(e["what"] == "send" or e["what"] == "cancel" for log in logs.values() for e in log)
    return {"orders": len(logs), "deadline": DEADLINE, "options": asdict(options), "faults": asdict(faults), **score(results, targets), "causes": causes, "calls": calls, "fallbacks": fallbacks,
            "cases": {ref: {**results[ref], "events": logs[ref]} for ref in logs}}


def waits(options: Options, faults: Faults, targets: dict[str, float] = TARGETS) -> list[dict]:
    out = []
    for w in WAITS:
        s = score({ref: judge(e) for ref, e in simulate(replace(options, fallback_after=w), faults).items()}, targets)
        out.append({"wait": w, "go": s["go"], **{c["id"]: c["count"] for c in s["checks"]}, "ok": {c["id"]: c["ok"] for c in s["checks"]}})
    return out
