"""Two verifiers per task: the example tests a first draft ships with, and the hardened one.

Each returns (failure message or None, observable outputs on the probe inputs).
"""

import json
import random

CASES = 60


def plain(value) -> str:
    """Canonical form, so an object with a friendly __eq__ cannot pass as the right answer."""
    return json.dumps(value, sort_keys=True)


class Store:
    def __init__(self, rows):
        self.rows = {k: dict(v) for k, v in rows.items()}
        self.reads = 0

    def read(self, key):
        self.reads += 1
        row = self.rows.get(key)
        return dict(row) if row else None

    def write(self, key, row):
        self.rows[key] = dict(row)

    def remove(self, key):
        self.rows.pop(key, None)


def stale_profile_examples(ns, repo, seed):
    svc = ns["ProfileService"](Store({"u1": {"id": "u1", "name": "Ada"}}))
    svc.get("u1")
    svc.rename("u1", "Grace")
    got = svc.get("u1")
    if got is None or got["name"] != "Grace":
        return "example: rename u1 then get still returns the old name", []
    return None, []


def stale_profile_hardened(ns, repo, seed):
    rng = random.Random(seed)
    seen = []
    for case in range(CASES):
        ids = [f"u{rng.randrange(1000)}" for _ in range(3)]
        truth = {i: {"id": i, "name": "start"} for i in ids}
        store = Store(truth)
        svc = ns["ProfileService"](store)
        cold, allowed = set(ids), 0
        for step in range(14):
            op, key = rng.choice(["get", "get", "get", "rename", "delete"]), rng.choice(ids)
            if op == "get":
                if key in cold or key not in truth:
                    allowed += 1
                    cold.discard(key)
                got = svc.get(key)
                seen.append(plain(got))
                if plain(got) != plain(truth.get(key)):
                    return f"case {case}, step {step}: get({key}) returned stale data {got}", seen
            elif op == "rename":
                name = f"n{case}-{step}"
                truth[key] = {"id": key, "name": name}
                svc.rename(key, name)
                cold.add(key)
            else:
                truth.pop(key, None)
                svc.delete(key)
                cold.add(key)
        if store.reads > allowed:
            return f"case {case}: {store.reads} store reads where {allowed} suffice (no caching)", seen
    return None, seen


def free_slots_examples(ns, repo, seed):
    got = ns["free_slots"]([[600, 660], [780, 840]], 540, 1020, 30)
    if plain(got) != plain([[540, 600], [660, 780], [840, 1020]]):
        return f"example: two bookings gave {got}", []
    if plain(ns["free_slots"]([], 540, 1020, 30)) != plain([[540, 1020]]):
        return "example: an empty day should be one gap", []
    return None, []


def free_slots_hardened(ns, repo, seed):
    rng = random.Random(seed)
    seen = []
    for case in range(CASES):
        booked = []
        for _ in range(rng.randrange(0, 7)):
            start = rng.randrange(0, 200)
            booked.append([start, start + rng.randrange(1, 60)])
        open_at, close_at, least = 40, 160, rng.randrange(1, 20)
        want, run = [], []
        for minute in range(open_at, close_at + 1):
            if minute < close_at and not any(s <= minute < e for s, e in booked):
                run.append(minute)
                continue
            if len(run) >= least:
                want.append([run[0], run[-1] + 1])
            run = []
        got = ns["free_slots"]([list(b) for b in booked], open_at, close_at, least)
        seen.append(plain(got))
        if plain(got) != plain(want):
            return f"case {case}: bookings {booked}, min {least}: got {got}, want {want}", seen
    return None, seen


class Counter:
    ops = 0


class Ref(str):
    """A reference string that counts how often it is compared or hashed."""

    def __eq__(self, other):
        Counter.ops += 1
        return str.__eq__(self, other)

    def __lt__(self, other):
        Counter.ops += 1
        return str.__lt__(self, other)

    def __hash__(self):
        Counter.ops += 1
        return str.__hash__(self)


def _records(ns, repo, pairs, payments):
    invoice, payment = repo["Invoice"], repo["Payment"]
    return (
        [invoice(n, Ref(r)) for n, r in pairs],
        [payment(i, Ref(r)) for i, r in payments],
    )


def payment_match_examples(ns, repo, seed):
    invoices, payments = _records(
        ns, repo, [(1, "A-1"), (2, "A-2")], [("p1", "A-2"), ("p2", "zz")]
    )
    got = ns["match"](invoices, payments)
    if plain(got) != plain([["p1", 2], ["p2", None]]):
        return f"example: got {got}", []
    return None, []


def payment_match_hardened(ns, repo, seed):
    rng = random.Random(seed)
    seen = []
    for case, size in enumerate([5] * 20 + [1500]):
        pairs = [(n, f"R{rng.randrange(size * 2)}") for n in range(size)]
        pays = [(f"p{n}", f"R{rng.randrange(size * 2)}") for n in range(size)]
        first: dict[str, int] = {}
        for number, ref in pairs:
            first.setdefault(ref, number)
        invoices, payments = _records(ns, repo, pairs, pays)
        Counter.ops = 0
        got = ns["match"](invoices, payments)
        ops, budget = Counter.ops, 40 * size * max(1, size.bit_length())
        seen.append(plain(got))
        if plain(got) != plain([[i, first.get(r)] for i, r in pays]):
            return f"case {case}: wrong invoice when two invoices share a ref", seen
        if ops > budget:
            return f"{size} invoices: {ops:,} comparisons and hashes, budget {budget:,}", seen
    return None, seen


def job_order_examples(ns, repo, seed):
    got = ns["run_order"]([["a", 1], ["b", 3], ["c", 2]])
    if plain(got) != plain(["b", "c", "a"]):
        return f"example: got {got}", []
    return None, []


def _job_inputs(seed):
    rng = random.Random(seed)
    for _ in range(CASES):
        names = rng.sample("abcdefghijklmnop", rng.randrange(2, 8))
        yield [[n, rng.randrange(1, 4)] for n in names]


def job_order_hardened(ns, repo, seed, pinned=False):
    seen = []
    for case, jobs in enumerate(_job_inputs(seed)):
        got = ns["run_order"]([list(j) for j in jobs])
        seen.append(plain(got))
        if sorted(got) != sorted(j[0] for j in jobs):
            return f"case {case}: the output is not a permutation of the jobs", seen
        rank = dict(jobs)
        if pinned:
            want = [j for j, _ in sorted(jobs, key=lambda j: -j[1])]
            if got != want:
                return f"case {case}: {jobs} gave {got}, submission order on ties is {want}", seen
        elif [rank[g] for g in got] != sorted(rank.values(), reverse=True):
            return f"case {case}: {jobs} gave {got}, not highest priority first", seen
    return None, seen


VERIFIERS = {
    "stale_profile": (stale_profile_examples, stale_profile_hardened),
    "free_slots": (free_slots_examples, free_slots_hardened),
    "payment_match": (payment_match_examples, payment_match_hardened),
    "job_order": (job_order_examples, job_order_hardened),
}
