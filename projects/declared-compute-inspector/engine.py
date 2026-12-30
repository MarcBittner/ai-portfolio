"""Simulated audit of a cluster's declared compute: Merkle commitment, sampled openings, recomputed filler."""
import hashlib
import json
import math
import random

CHIPS, WINDOWS, CAPACITY, CHAIN = 8, 24, 40, 16
HIDDEN_CHIPS, HIDDEN_WINDOWS = range(0, 4), range(8, 18)
SCENARIOS = {
    "honest": "Honest operator",
    "shortfall": "Hidden job, filler simply missing",
    "faked": "Hidden job, filler answers invented",
    "rewritten": "Hidden job, log edited after commitment",
}


def sha(data):
    return hashlib.sha256(data).digest()


def nonce(seed, window):
    # In a real protocol the inspector releases this only when the window opens.
    return sha(f"inspector:{seed}:{window}".encode())


def filler(seed, window, chip, unit):
    h = nonce(seed, window) + f":{chip}:{unit}".encode()
    for _ in range(CHAIN):
        h = sha(h)
    return h.hex()[:16]


def leaf(record):
    return sha(b"\x00" + json.dumps(record, sort_keys=True, separators=(",", ":")).encode())


def node(a, b):
    return sha(b"\x01" + a + b)


def tree(leaves):
    levels = [leaves]
    while len(levels[-1]) > 1:
        row = levels[-1]
        levels.append([node(row[i], row[i + 1]) if i + 1 < len(row) else row[i] for i in range(0, len(row), 2)])
    return levels


def proof(levels, index):
    path = []
    for row in levels[:-1]:
        other = index ^ 1
        if other < len(row):
            path.append(["L" if other < index else "R", row[other].hex()])
        index //= 2
    return path


def check_proof(record, path, root):
    h = leaf(record)
    for side, sibling in path:
        s = bytes.fromhex(sibling)
        h = node(s, h) if side == "L" else node(h, s)
    return h.hex() == root


def build(scenario, hidden, seed):
    """Returns (committed records, records shown at inspection time, ids of records that are wrong)."""
    rng = random.Random(f"ops:{seed}")
    committed, shown, bad = [], [], []
    for window in range(WINDOWS):
        for chip in range(CHIPS):
            declared = rng.randint(14, CAPACITY - 16)
            secret = hidden if scenario != "honest" and chip in HIDDEN_CHIPS and window in HIDDEN_WINDOWS else 0
            free = CAPACITY - declared
            done = free - min(secret, free)
            answers = [filler(seed, window, chip, u) for u in range(done)]
            if scenario in ("faked", "rewritten"):
                answers += [f"{rng.getrandbits(64):016x}" for _ in range(free - done)]
            traffic = declared * 12 + rng.randint(0, 40) + secret * 90
            record = {"id": f"w{window:02d}-c{chip}", "window": window, "chip": chip, "declared_units": declared,
                      "interconnect_gb": traffic, "filler": answers}
            committed.append(record)
            if scenario == "rewritten" and secret:
                record = dict(record, interconnect_gb=traffic - secret * 90)
            shown.append(record)
            if secret:
                bad.append(record["id"])
    return committed, shown, bad


def miss_one(total, fake, units):
    """Chance that recomputing `units` of `total` answers, `fake` of them invented, sees none of the invented."""
    units = min(units, total)
    return math.comb(total - fake, units) / math.comb(total, units)


def miss_all(detect, samples):
    """Chance that `samples` records drawn without replacement all pass; detect[i] is record i's chance to fail."""
    # ways[k] = sum over all k-record subsets of the product of their pass chances
    ways = [1.0] + [0.0] * samples
    for d in detect:
        for k in range(samples, 0, -1):
            ways[k] += ways[k - 1] * (1 - d)
    return ways[samples] / math.comb(len(detect), samples)


def clamp(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} must be a whole number from {low} to {high}")
    return value


def inspect(scenario="honest", hidden=12, samples=16, units=4, seed=1):
    if not isinstance(scenario, str) or scenario not in SCENARIOS:
        raise ValueError("scenario must be one of: " + ", ".join(SCENARIOS))
    hidden = clamp(hidden, 1, 16, "hidden")
    samples = clamp(samples, 1, CHIPS * WINDOWS, "samples")
    units = clamp(units, 1, CAPACITY, "units")
    seed = clamp(seed, 0, 10**6, "seed")

    committed, shown, bad = build(scenario, hidden, seed)
    levels = tree([leaf(r) for r in committed])
    root = levels[-1][0].hex()
    draw = random.Random(f"inspector:{seed}:{samples}:{units}")
    rows = []
    for index in sorted(draw.sample(range(len(shown)), samples)):
        record = shown[index]
        path = proof(levels, index)
        in_log = check_proof(record, path, root)
        free = CAPACITY - record["declared_units"]
        missing = free - len(record["filler"])
        picked = draw.sample(range(len(record["filler"])), min(units, len(record["filler"])))
        wrong = sum(record["filler"][u] != filler(seed, record["window"], record["chip"], u) for u in picked)
        failures = []
        if not in_log:
            failures.append("not the record that was committed")
        if missing:
            failures.append(f"{missing} units unaccounted for")
        if wrong:
            failures.append(f"{wrong} of {len(picked)} recomputed answers are wrong")
        rows.append({"id": record["id"], "declared": record["declared_units"], "filled": len(record["filler"]),
                     "traffic": record["interconnect_gb"], "recomputed": len(picked), "failures": failures,
                     "record": record, "proof": path})

    detect = []
    original = {r["id"]: r for r in committed}
    for record in shown:
        free = CAPACITY - record["declared_units"]
        fake = sum(a != filler(seed, record["window"], record["chip"], u) for u, a in enumerate(record["filler"]))
        if len(record["filler"]) < free or record != original[record["id"]]:
            detect.append(1.0)
        else:
            detect.append(1 - miss_one(len(record["filler"]), fake, units) if fake else 0.0)
    catch = 1 - miss_all(detect, samples)
    need = None
    if bad:
        low, high = 1, len(detect)
        while low < high:
            mid = (low + high) // 2
            low, high = (low, mid) if miss_all(detect, mid) <= 0.05 else (mid + 1, high)
        need = low if miss_all(detect, low) <= 0.05 else None

    return {"scenario": scenario, "root": root, "records": len(shown), "samples": samples, "units": units,
            "caught": any(r["failures"] for r in rows), "rows": rows,
            "work_recomputed": sum(r["recomputed"] for r in rows),
            "truth": {"bad_records": len(bad), "catch_chance": round(catch, 4), "samples_for_95": need}}
