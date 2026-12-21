from __future__ import annotations

import random
from dataclasses import dataclass, field

FINALITY = {"ethereum": 4, "base": 3, "solana": 2}
TIP_LAG = {"ethereum": 1, "base": 0, "solana": 4}
FRESHNESS_TARGET = 2
HEIGHT = 36
ACCOUNTS = [f"acct-{i:02d}" for i in range(12)]
UNIT = 1_000_000


@dataclass
class Feed:
    messages: list[dict] = field(default_factory=list)
    truth_supply: dict[str, int] = field(default_factory=dict)
    truth_holders: dict[str, dict[str, int]] = field(default_factory=dict)
    injected: dict[str, int] = field(default_factory=dict)


def _canonical(rnd: random.Random):
    events: dict[str, list[dict]] = {c: [] for c in FINALITY}
    bal: dict[str, dict[str, int]] = {c: {} for c in FINALITY}
    n = 0
    for chain in FINALITY:
        for block in range(1, HEIGHT + 1):
            for _ in range(rnd.choice([0, 1, 1, 2, 3])):
                funded = [a for a, v in bal[chain].items() if v > 0]
                roll = rnd.random()
                if roll < 0.15 or not funded:
                    kind, acct, cp, amt = "mint", rnd.choice(ACCOUNTS), "", rnd.randint(1000, 9000) * UNIT
                elif roll < 0.25:
                    acct = rnd.choice(funded)
                    kind, cp, amt = "burn", "", rnd.randint(1, bal[chain][acct] // UNIT) * UNIT
                elif roll < 0.8:
                    acct = rnd.choice(funded)
                    cp = rnd.choice([a for a in ACCOUNTS if a != acct])
                    kind, amt = "transfer", rnd.randint(1, bal[chain][acct] // UNIT) * UNIT
                else:
                    acct = rnd.choice(funded)
                    kind, cp, amt = "yield", "", max(1, bal[chain][acct] // 200)
                n += 1
                ev = {"type": "event", "id": f"{chain}:tx{n}", "chain": chain, "block": block, "kind": kind,
                      "account": acct, "counterparty": cp, "amount": amt}
                apply(bal[chain], ev)
                events[chain].append(ev)
    return events, bal


def apply(bal: dict[str, int], ev: dict) -> None:
    k, a, amt = ev["kind"], ev["account"], ev["amount"]
    if k in ("mint", "yield"):
        bal[a] = bal.get(a, 0) + amt
    elif k == "burn":
        bal[a] -= amt
    else:
        bal[a] -= amt
        bal[ev["counterparty"]] = bal.get(ev["counterparty"], 0) + amt


def build(replays: bool = True, reorgs: bool = True, late: bool = True, seed: int = 7) -> Feed:
    rnd = random.Random(seed)
    events, bal = _canonical(rnd)
    feed = Feed()
    feed.truth_holders = {c: {a: v for a, v in b.items() if v} for c, b in bal.items()}
    feed.truth_supply = {c: sum(b.values()) for c, b in bal.items()}
    reorg_at = {"ethereum": 20, "base": 27, "solana": 14} if reorgs else {}
    withheld: list[dict] = []
    if late:
        for chain in FINALITY:
            pool = [e for e in events[chain] if e["block"] <= HEIGHT - 10]
            withheld += rnd.sample(pool, 2)
    withheld_ids = {e["id"] for e in withheld}
    ghosts = replayed = 0
    seq = 0
    for block in range(1, HEIGHT + 1):
        for chain in FINALITY:
            r = reorg_at.get(chain)
            if r == block:
                for gb in (block, block + 1):
                    seq += 1
                    feed.messages.append({"type": "event", "id": f"{chain}:ghost{seq}", "chain": chain, "block": gb,
                                          "kind": "mint", "account": rnd.choice(ACCOUNTS), "counterparty": "",
                                          "amount": rnd.randint(500, 4000) * UNIT})
                    ghosts += 1
                feed.messages.append({"type": "head", "chain": chain, "height": block + 1})
                feed.messages.append({"type": "reorg", "chain": chain, "from_block": block})
            for ev in events[chain]:
                if ev["block"] != block or ev["id"] in withheld_ids:
                    continue
                feed.messages.append(dict(ev))
                if replays and rnd.random() < 0.12:
                    feed.messages.append(dict(ev))
                    replayed += 1
            feed.messages.append({"type": "head", "chain": chain, "height": block})
    for ev in withheld:
        feed.messages.append(dict(ev))
    feed.injected = {"replayed_events": replayed, "reorged_out_events": ghosts, "late_events": len(withheld)}
    return feed
