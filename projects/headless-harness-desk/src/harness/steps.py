import hashlib
import re

N = r"(\d{1,7})"


def draw(*key) -> float:
    return int.from_bytes(hashlib.sha256("|".join(map(str, key)).encode()).digest()[:8], "big") / 2**64


def _set(field):
    def run(ctx, args, tenant, seed):
        ctx[field] = int(args[0])
        return True, f"{field.replace('_', ' ')} = {args[0]}"

    return run


def _quote(ctx, args, tenant, seed):
    if "age" not in ctx:
        return False, "no driver age was given"
    claims, value, age = ctx.get("claims", 0), ctx.get("value", 20000), ctx["age"]
    if age < 18:
        decision = "declined"
    elif claims >= tenant["refer_at"] or value > tenant["max_value"]:
        decision = "referred"
    else:
        decision = "approved"
    ctx.update(decision=decision, premium=300 + value // 100 + 180 * claims + (250 if age < 25 else 0))
    # seeded, so a replay with the same seed gives the same latency
    ctx["latency"] = int(250 + 700 * draw(*seed, "latency"))
    return True, f"{decision}, premium {ctx['premium']}, partner answered in {ctx['latency']} ms"


def _needs_quote(check):
    def run(ctx, args, tenant, seed):
        if "decision" not in ctx:
            return False, "no quote was requested first"
        return check(ctx, args)

    return run


LIBRARY = [
    ("age", rf"a driver aged {N}", "a driver aged {}", _set("age")),
    ("claims", rf"{N} prior claims?", "{} prior claims", _set("claims")),
    ("value", rf"a vehicle worth {N}", "a vehicle worth {}", _set("value")),
    ("quote", r"a quote is requested", "a quote is requested", _quote),
    ("decision", r"the quote is (approved|referred|declined)", "the quote is {}",
     _needs_quote(lambda c, a: (c["decision"] == a[0].lower(), f"quote is {c['decision']}"))),
    ("premium", rf"the premium is under {N}", "the premium is under {}",
     _needs_quote(lambda c, a: (c["premium"] < int(a[0]), f"premium is {c['premium']}"))),
    ("latency", rf"the rating partner answers within {N} ms", "the rating partner answers within {} ms",
     _needs_quote(lambda c, a: (c["latency"] <= int(a[0]), f"answered in {c['latency']} ms"))),
]
BY_ID = {i: (pattern, phrase, run) for i, pattern, phrase, run in LIBRARY}


def match(text: str) -> tuple[str, list[str]] | None:
    for step_id, pattern, _, _ in LIBRARY:
        if m := re.fullmatch(pattern, text, re.I):
            return step_id, list(m.groups())
    return None
