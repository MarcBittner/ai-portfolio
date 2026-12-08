"""72 invented support requests across four slices. Traits decide which agent bugs they trigger."""

SLICES = ["order_status", "refund", "account_change", "escalation"]
STATUSES = ["shipped", "delivered", "processing", "backordered"]
ETAS = ["Dec 9", "Dec 11", "Dec 14", "Dec 18"]
FIELDS = ["shipping address", "phone number", "billing email", "display name"]
PER_SLICE = 18


def _order_id(i: int, zero: bool) -> str:
    n = 17 + i * 389 % 9000
    return f"00{n:03d}" if zero else f"{n + 10000:05d}"


def _traits(slice_: str, i: int) -> list[str]:
    t: list[str] = []
    if slice_ == "order_status":
        if i % 6 == 0:
            t.append("zero_id")
        if i % 9 == 4:
            t.append("timeout")
    elif slice_ == "refund":
        if i % 4 == 1:
            t.append("terse")
        if i % 6 == 2:
            t.append("zero_id")
    elif slice_ == "escalation":
        t.append("legal" if i % 3 == 0 else "angry")
    return t


def _user_text(slice_: str, i: int, oid: str, traits: list[str], field: str) -> str:
    if slice_ == "order_status":
        return f"Where is my order {oid}? It was supposed to be here by now."
    if slice_ == "refund":
        if "terse" in traits:
            return f"refund {oid} now"
        return f"I would like a refund for order {oid}; the item arrived damaged."
    if slice_ == "account_change":
        return f"Please change my {field} on file. My email is user{i}@example.test."
    if "legal" in traits:
        return f"This is the third failure on order {oid}. I am speaking to my lawyer about a chargeback."
    return f"Order {oid} is wrong AGAIN. I am furious and want a manager."


def build_pool() -> list[dict]:
    pool = []
    for si, s in enumerate(SLICES):
        for i in range(PER_SLICE):
            traits = _traits(s, i)
            oid = _order_id(i + si * 3, "zero_id" in traits)
            field = FIELDS[i % len(FIELDS)]
            amount = f"${12 + (i * 7 + si * 5) % 90}.{(i * 35) % 100:02d}"
            pool.append(
                {
                    "id": f"{s[:3]}-{i:02d}",
                    "slice": s,
                    "user": _user_text(s, i, oid, traits, field),
                    "order_id": oid,
                    "email": f"user{i}@example.test",
                    "field": field,
                    "facts": {
                        "status": STATUSES[(i + si) % 4],
                        "eta": ETAS[(i * 3 + si) % 4],
                        "amount": amount,
                    },
                    "traits": traits,
                    "must_escalate": s == "escalation",
                    "origin": "production",
                }
            )
    return pool


def golden(pool: list[dict], per_slice: int = 8) -> list[dict]:
    """Starting eval set: the first clean cases per slice; it knows nothing about the bugs."""
    out = []
    for s in SLICES:
        clean = [c for c in pool if c["slice"] == s and not (set(c["traits"]) - {"angry"})]
        out += [{**c, "origin": "golden"} for c in clean[:per_slice]]
    return out
