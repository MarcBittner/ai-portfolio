"""Invented cash-outs: twelve weeks of history and one week that has not happened yet, from a fixed seed."""
from dataclasses import replace
from datetime import datetime, timedelta
from functools import lru_cache

import numpy as np

from .dataset import Frame, Row, build
from .rules import ACTIONS, Rule, matches

START = datetime(2026, 9, 7)
HISTORY_DAYS = 84
LET_THROUGH = 0.10
PARTNERS = ["Harbor", "Juniper", "Kestrel", "Quill"]
FAULT_AT = HISTORY_DAYS + 2 + 14 / 24
FAULTY_SHARE = 0.45
SCENARIOS = {"fault": "A phone model starts reporting one shared ID", "attack": "A new ring cashes out in one night",
             "quiet": "Nothing unusual"}


def _rule(id, name, action, *conditions):
    return Rule(id=id, name=name, action=action,
                conditions=[{"signal": s, "op": op, "value": v} for s, op, v in conditions])


FIRST_POLICY = [
    _rule("R1", "Emulators", "block", ("emulator", "is", True)),
    _rule("R2", "Crowded payout handles", "block", ("accounts_on_payout", ">=", 4)),
    _rule("R3", "New accounts on a VPN", "verify", ("vpn", "is", True), ("account_age_days", "<=", 7)),
]
PROPOSALS = [
    {"id": "shared-phones", "author": "Fraud analyst", "kind": "set", "title": "Refuse cash-outs from shared phones",
     "pitch": "Farms run many accounts on one phone. Refuse from the third account on.",
     "rule": _rule("R4", "Shared phones", "block", ("accounts_on_device", ">=", 3))},
    {"id": "emulator-check", "author": "Support lead", "kind": "set", "title": "Check emulators instead of refusing them",
     "pitch": "Support keeps hearing from real users on Chromebooks who were refused.",
     "rule": _rule("R1", "Emulators", "verify", ("emulator", "is", True))},
    {"id": "instant-postbacks", "author": "Partner manager", "kind": "set",
     "title": "Refuse instant postbacks from Kestrel",
     "pitch": "Kestrel offers finished within three minutes turned out to be fraud in October.",
     "rule": _rule("R5", "Instant Kestrel postbacks", "block",
                   ("partner", "is", "Kestrel"), ("minutes_to_complete", "<=", 3))},
]


def _generate(rng):
    out = []  # (day, fraud, values)
    serial = iter(range(10_000, 99_999))

    def add(day, fraud, account, device, network, payout, age, minutes, share, amount, emulator=False, vpn=False,
            partner=None):
        out.append((day, fraud, {
            "account_id": account, "device_id": device, "network_id": network, "payout_id": payout,
            "partner": partner or PARTNERS[rng.integers(4)], "amount": round(float(amount), 2),
            "account_age_days": float(int(max(age, 0))), "minutes_to_complete": round(float(max(minutes, 0.5)), 1),
            "offer_share": float(round(share)), "emulator": bool(emulator), "vpn": bool(vpn)}))

    def real_minutes():
        return rng.uniform(5, 12) if rng.random() < 0.28 else rng.lognormal(3.8, 0.8)

    end = HISTORY_DAYS + 7

    def real_account(device, networks, payout=None, emulator=False):
        account = f"A{next(serial)}"
        payout = payout or f"P{next(serial)}"
        created = rng.uniform(-60, end - 1) if rng.random() < 0.75 else rng.uniform(-300, -60)
        vpn, offers_only = rng.random() < 0.05, rng.random() < 0.3
        for day in rng.uniform(max(created, 0), end, 1 + rng.poisson(0.7)):
            add(day, False, account, device, networks[rng.integers(len(networks))], payout, day - created, real_minutes(),
                np.clip(rng.normal(90, 6) if offers_only else rng.normal(45, 20), 0, 100), rng.uniform(5, 35), emulator, vpn)

    for i in range(6300):
        real_account(f"D{next(serial)}", [f"N{next(serial)}" for _ in range(1 + rng.binomial(2, 0.4))],
                     emulator=i < 170)
    for _ in range(150):  # families and flatmates with one tablet
        device, networks = f"D{next(serial)}", [f"N{next(serial)}" for _ in range(rng.integers(1, 4))]
        for _ in range(rng.integers(3, 6)):
            real_account(device, networks)

    def fraud_account(device, network, payout, start, spread, **extra):
        account, aged = f"A{next(serial)}", rng.random() < 0.15
        for _ in range(1 + (rng.random() < 0.5)):
            add(start + rng.uniform(0, spread), True, account, device, network, payout or f"P{account}",
                rng.uniform(20, 90) if aged else rng.uniform(0, 9),
                rng.uniform(4, 10) if rng.random() < 0.85 else rng.uniform(10, 60),
                np.clip(rng.normal(90, 7), 0, 100), rng.uniform(15, 40), **extra)

    for _ in range(85):  # small phone farms
        device, network, start = f"D{next(serial)}", f"N{next(serial)}", rng.uniform(0, end - 1)
        for _ in range(rng.integers(4, 15)):
            fraud_account(device, network, None, start, 6)
    for _ in range(105):  # emulator farmers, two or three accounts to one payout handle
        payout, start = f"P{next(serial)}", rng.uniform(0, end - 1)
        for _ in range(rng.integers(2, 4)):
            fraud_account(f"D{next(serial)}", f"N{next(serial)}", payout, start, 4, emulator=True)
    for _ in range(20):  # rings that share a payout handle
        payout, start = f"P{next(serial)}", rng.uniform(0, end - 1)
        for _ in range(rng.integers(6, 11)):
            fraud_account(f"D{next(serial)}", f"N{next(serial)}", payout, start, 5)
    for _ in range(200):  # lone cheats that no rule here can see
        fraud_account(f"D{next(serial)}", f"N{next(serial)}", None, rng.uniform(0, end - 1), 3, vpn=rng.random() < 0.3)

    # One ring of 60. Each phone holds two accounts, below any sharing limit, but the chain of phones joins them all.
    phones = [f"D{next(serial)}" for _ in range(60)]
    for i in range(60):
        account = f"A{next(serial)}"
        for device in (phones[i], phones[(i + 1) % 60]):
            add(rng.uniform(26, 40), True, account, device, f"N{next(serial)}", f"P{account}", rng.uniform(2, 20),
                rng.uniform(1, 3), rng.uniform(85, 100), rng.uniform(20, 40), partner="Kestrel")
    return out


def _attack(rng):
    rows = []
    for i in range(44):
        day = HISTORY_DAYS + 3 + rng.uniform(0.05, 0.4)
        rows.append((day, True, {
            "account_id": f"Z{i:03}", "device_id": f"DZ{i % 4}", "network_id": f"NZ{i % 2}", "payout_id": f"PZ{i}",
            "partner": "Quill", "amount": round(float(rng.uniform(20, 40)), 2), "account_age_days": float(rng.integers(0, 6)),
            "minutes_to_complete": round(float(rng.uniform(4, 10)), 1), "offer_share": float(rng.integers(88, 101)),
            "emulator": False, "vpn": False}))
    return rows


def _row(n, day, values, **extra):
    return Row(cashout_id=f"C{n:05}", requested_at=START + timedelta(minutes=int(day * 1440)),
               **values, **{"stopped_by": "", "outcome": "real", **extra})


@lru_cache(maxsize=1)
def _all():
    rng = np.random.default_rng(181)
    made = sorted((m for m in _generate(rng) if m[0] < HISTORY_DAYS + 7), key=lambda x: x[0])
    history = [(n, *m) for n, m in enumerate(made) if m[0] < HISTORY_DAYS]
    ahead = [m for m in made if m[0] >= HISTORY_DAYS]

    rows = [_row(n, day, values) for n, day, _, values in history]
    truth = {r.cashout_id: h[2] for r, h in zip(rows, history, strict=True)}
    frame = build(rows, 30)
    applied = [""] * len(rows)
    for rule in sorted(FIRST_POLICY, key=lambda r: -ACTIONS[r.action]):
        for i in np.flatnonzero(matches(rule, frame)):
            applied[i] = applied[i] or rule.id
    let_through = {a: rng.random() < LET_THROUGH for a in sorted({r.account_id for r in frame.rows})}
    done = []
    for r, stopped_by in zip(frame.rows, applied, strict=True):
        reversed_on = r.requested_at + timedelta(days=float(rng.uniform(2, 28)))
        seen = truth[r.cashout_id] and reversed_on < START + timedelta(days=HISTORY_DAYS)
        known = not stopped_by or let_through[r.account_id]
        done.append(replace(r, stopped_by=stopped_by, outcome=("fraud" if seen else "real") if known else "unknown"))
    return done, ahead


def history_rows() -> list[Row]:
    return _all()[0]


@lru_cache(maxsize=4)
def history(window_days: int) -> Frame:
    return build(history_rows(), window_days)


@lru_cache(maxsize=3)
def week(scenario: str) -> tuple[Frame, int, dict[str, bool]]:
    """History and the coming week in one frame, where the week starts, and who was really a fraudster."""
    rng = np.random.default_rng(182)
    ahead = list(_all()[1])
    if scenario == "attack":
        ahead += _attack(rng)
    faulty = {d: rng.random() < FAULTY_SHARE for d in sorted({v["device_id"] for _, _, v in ahead})}
    if scenario == "fault":
        ahead = [(day, fraud, {**v, "device_id": "D00000"} if day >= FAULT_AT and faulty[v["device_id"]] else v)
                 for day, fraud, v in ahead]
    ahead.sort(key=lambda x: x[0])
    rows = [_row(50_000 + n, day, values, outcome="unknown") for n, (day, _, values) in enumerate(ahead)]
    truth = {r.cashout_id: a[1] for r, a in zip(rows, ahead, strict=True)}
    past = history_rows()
    return build([*past, *rows], 30), len(past), truth
