"""A lunch rush on three registers while the primary card processor falls over."""

import random
from dataclasses import asdict, dataclass, field

PRIMARY, BACKUP = "primary", "backup"
SALES = 90
MINUTES = 30
OUTAGE = (8, 20)

# What the provider really did, and what the register gets to see.
FAULTS = {
    "refused": (False, "connect ECONNREFUSED: nothing was sent", False),
    "rejected": (False, "503: request not accepted", False),
    "lost_request": (False, "timeout after 10s, no response", True),
    "lost_reply": (True, "timeout after 10s, no response", True),
}


@dataclass(frozen=True)
class Policy:
    same_key_on_retry: bool = True
    check_before_switch: bool = True
    offline_limit_cents: int = 7500


@dataclass
class Attempt:
    provider: str
    key: str
    saw: str
    charged: bool


@dataclass
class Sale:
    id: str
    minute: float
    register: int
    cents: int
    state: str = "new"
    attempts: list[Attempt] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def charges(self) -> int:
        return sum(a.charged for a in self.attempts)


class Processor:
    def __init__(self, name: str):
        self.name = name
        self.captured: dict[str, int] = {}

    def charge(self, key: str, cents: int, fault: str | None) -> Attempt:
        replay = key in self.captured
        if fault is None:
            self.captured[key] = cents
            saw = "approved (same key, original charge returned)" if replay else "approved"
            return Attempt(self.name, key, saw, not replay)
        happened, saw, _ = FAULTS[fault]
        charged = happened and not replay
        if happened:
            self.captured[key] = cents
        return Attempt(self.name, key, saw, charged)


def make_sales(seed: int) -> list[tuple[Sale, list[str | None]]]:
    rng = random.Random(seed)
    out = []
    for i, minute in enumerate(sorted(rng.uniform(0, MINUTES) for _ in range(SALES))):
        register, cents = rng.randint(1, 3), rng.randint(18, 160) * 100
        sale = Sale(f"S-{1001 + i}", round(minute, 1), register, cents)
        faults: list[str | None] = [None, None]
        if OUTAGE[0] <= minute < OUTAGE[1]:
            first = rng.choices(list(FAULTS), weights=[3, 2, 2, 3])[0]
            second = rng.choices([None, *FAULTS], weights=[3, 3, 1, 1, 2])[0]
            faults = [first, second]
        out.append((sale, faults))
    return out


def ring_up(sale: Sale, faults: list[str | None], policy: Policy, procs: dict) -> None:
    primary = procs[PRIMARY]
    maybe_charged = False
    for n, fault in enumerate(faults):
        key = sale.id if policy.same_key_on_retry else f"{sale.id}-try{n + 1}"
        attempt = primary.charge(key, sale.cents, fault)
        sale.attempts.append(attempt)
        if fault is None:
            sale.state = "paid"
            return
        maybe_charged = maybe_charged or FAULTS[fault][2]

    if maybe_charged and policy.check_before_switch:
        # A timeout means "unknown", never "failed". Only the processor's own record settles it.
        sale.notes.append("Outcome unknown at the primary, so the backup is not tried.")
        if sale.cents <= policy.offline_limit_cents:
            sale.state = "held"
            sale.notes.append("Under the offline limit: goods released, payment settled later.")
        else:
            sale.state = "other_tender"
            sale.notes.append("Over the offline limit: register asks for cash, sale is flagged.")
        return

    if maybe_charged:
        sale.notes.append("Timed out, treated as failed, sent to the backup.")
    else:
        sale.notes.append("Primary definitely did not take the money, so the backup is safe.")
    sale.attempts.append(procs[BACKUP].charge(f"{sale.id}-backup", sale.cents, None))
    sale.state = "paid"


def reconcile(sale: Sale, procs: dict) -> None:
    """After recovery, ask the processor what it holds for each unknown sale."""
    primary = procs[PRIMARY]
    keys = {a.key for a in sale.attempts if a.provider == PRIMARY}
    found = [k for k in keys if k in primary.captured]
    if sale.state == "held":
        if found:
            sale.notes.append("Reconciled: the primary already has the charge. Marked paid.")
        else:
            sale.attempts.append(primary.charge(sale.id, sale.cents, None))
            sale.notes.append("Reconciled: no charge on file. Captured once with the same key.")
        sale.state = "paid"
    elif sale.state == "other_tender" and found:
        sale.notes.append("Reconciled: the card was charged as well as the cash. Card voided.")
        for a in sale.attempts:
            if a.key in found:
                primary.captured.pop(a.key, None)
                a.charged = False


def run(policy: Policy, seed: int = 7) -> dict:
    procs = {PRIMARY: Processor(PRIMARY), BACKUP: Processor(BACKUP)}
    sales = make_sales(seed)
    for sale, faults in sales:
        ring_up(sale, faults, policy, procs)
    rows = [s for s, _ in sales]
    at_register = {
        "paid": sum(s.state == "paid" for s in rows),
        "held": sum(s.state == "held" for s in rows),
        "other_tender": sum(s.state == "other_tender" for s in rows),
    }
    for sale in rows:
        reconcile(sale, procs)
    twice = [s for s in rows if s.charges > 1]
    return {
        "sales": len(rows),
        "outage_minutes": list(OUTAGE),
        "at_register": at_register,
        "left_unpaid": sum(s.state == "paid" and s.charges == 0 for s in rows),
        "double_charged": len(twice),
        "overcharged_cents": sum(s.cents * (s.charges - 1) for s in twice),
        "rows": [
            asdict(s) | {"charges": s.charges}
            for s, faults in sales
            if faults[0] is not None
        ],
    }
