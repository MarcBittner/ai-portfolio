"""Writes src/signoff/data/accounts.csv, always the same. Run: python tools/make_sample.py"""

import csv
import random
from pathlib import Path

OUT = Path(__file__).parent.parent / "src" / "signoff" / "data" / "accounts.csv"
COLUMNS = [
    "account", "week", "decisions", "solver_matches", "think_spread_ms", "longest_session_h", "one_way_share",
    "strong_folds", "device_tables", "new_device_withdrawals", "vpn_logins", "wallet_accounts", "bonus_share",
    "verdict", "appeal", "taken_usdt", "withdrew_after_h",
]
rng = random.Random(344)
rows = []


def between(low, high, digits=0):
    value = rng.uniform(low, high)
    return round(value, digits) if digits else int(value)


def add(half, ending, rate=None, decisions=None, taken=(0, 0), quick=0.5, **signals):
    decisions = between(*(decisions or (150, 3800)))
    rate = between(*(rate or (58, 81)), 2)
    row = {
        "week": rng.randint(1, 4) + (4 if half == "judging" else 0),
        "decisions": decisions, "solver_matches": round(decisions * rate / 100),
        "think_spread_ms": between(1300, 6200), "longest_session_h": between(1, 11, 1),
        "one_way_share": between(3, 38), "strong_folds": rng.choice((0, 0, 0, 1, 1, 2)),
        "device_tables": rng.choice((0, 0, 0, 0, 0, 1)), "new_device_withdrawals": 0,
        "vpn_logins": rng.choice((0, 0, 0, 0, 1, 2)), "wallet_accounts": rng.choice((1, 1, 1, 1, 2)),
        "bonus_share": between(0, 45), "verdict": "", "appeal": "", "taken_usdt": 0, "withdrew_after_h": "",
    }
    row.update({k: between(*v) if isinstance(v, tuple) else v for k, v in signals.items()})
    row["verdict"], row["appeal"] = {
        "cheat": ("confirmed", ""), "upheld": ("confirmed", "upheld"), "overturned": ("confirmed", "overturned"),
        "cleared": ("cleared", ""), "open": ("", "")}[ending]
    if ending in ("cheat", "upheld"):
        row["taken_usdt"] = between(*taken)
        if rng.random() < quick:
            row["withdrew_after_h"] = between(1, 20, 1)
        elif rng.random() < 0.5:
            row["withdrew_after_h"] = between(30, 160, 1)
    rows.append(row)


def group(half, endings, **signals):
    for ending, count in endings.items():
        for _ in range(count):
            add(half, ending, **signals)


for half in ("learning", "judging"):
    late = half == "judging"
    # Solver use shows over a long sample. A short one catches honest players on a good run.
    group(half, {"cheat": 27 if late else 29, "upheld": 7 if late else 5, "open": 6}, rate=(92.5, 97.5),
          decisions=(1650, 4200), taken=(1500, 8000), quick=0.6)
    group(half, {"cheat": 2, "open": 22 if late else 14}, rate=(88, 95), decisions=(220, 800), taken=(300, 900))
    group(half, {"overturned": 6 if late else 5, "cleared": 3}, rate=(87, 94), decisions=(210, 1100))
    group(half, {"overturned": 1, "cleared": 1}, rate=(86.5, 88.4), decisions=(2000, 3000))
    group(half, {"cheat": 25 if late else 23, "upheld": 3, "open": 2}, think_spread_ms=(90, 380),
          longest_session_h=(15, 40), taken=(700, 3200), quick=0.4)
    group(half, {"cheat": 7, "upheld": 1, "open": 10}, one_way_share=(72, 97), strong_folds=(3, 9),
          taken=(500, 2600), quick=0.5)
    group(half, {"cheat": 27, "upheld": 3, "open": 2}, device_tables=(6, 40), taken=(500, 2200), quick=0.3)
    group(half, {"cheat": 26, "upheld": 1, "open": 1}, new_device_withdrawals=(1, 4), taken=(300, 2600), quick=1)
    group(half, {"cheat": 5, "cleared": 47, "open": 14}, vpn_logins=(4, 30), taken=(100, 700), quick=0.4)
    group(half, {"cheat": 50, "cleared": 5, "overturned": 1, "open": 16}, wallet_accounts=(3, 9),
          bonus_share=(62, 100), taken=(60, 260), quick=0.3)
    group(half, {"open": 420, "cleared": 18})

rng.shuffle(rows)
for number, row in zip(rng.sample(range(1000, 9999), len(rows)), rows, strict=True):
    row["account"] = f"P-{number}"
OUT.parent.mkdir(exist_ok=True)
with OUT.open("w", newline="") as file:
    writer = csv.DictWriter(file, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
