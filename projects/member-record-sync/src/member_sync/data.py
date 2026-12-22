"""Invented members of a credit union ("core") and of an acquired bank ("bank")."""

import random

FIRST = "Ana Ben Carla Devin Elena Farid Grace Hugo Imani Jonah Keiko Liam Mara Nolan Oona Priya Quinn Rosa Sam Tessa".split()  # noqa: SIM905
LAST = "Alvarez Brooks Chen Dawson Ellis Fischer Gupta Haines Ito Jensen Kaur Lund Moreno Nakai Okafor Price Reyes Shah Tran Weber".split()  # noqa: SIM905


def person(i):
    r = random.Random(i)
    first, last = FIRST[i % 20], LAST[(i * 7 + i // 20) % 20]
    return {
        "full_name": f"{first} {last}",
        "birth_date": f"{r.randint(1945, 2004)}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}",
        "tax_last4": f"{r.randint(1000, 9999)}",
        "email": f"{first}.{last}{i}@example.com".lower(),
        "phone": f"360-555-{1000 + i:04d}",
        "balance": float(r.randint(400, 40000)),
    }


def change(system, n, op="I", day=1, **over):
    row = person(n)
    row.update(over)
    prefix = "C" if system == "core" else "B"
    return {"system": system, "op": op, "source_id": f"{prefix}-{n:04d}", "changed_on": f"2026-03-{day:02d}", **row}


def day_one():
    rows = [change("core", n) for n in range(1, 41)]
    for n in range(31, 61):
        over = {"full_name": person(n)["full_name"].upper()}
        if n % 3 == 0:
            over["email"] = f"new.address{n}@example.net"
        rows.append(change("bank", n, day=2, **over))
    bad = {r["source_id"]: r for r in rows}
    bad["C-0007"]["email"] = "ben.fischer(at)example"
    bad["B-0044"]["birth_date"] = "2091-05-14"
    bad["B-0052"]["tax_last4"] = ""
    return rows


def day_two():
    return [
        change("core", 3, "U", 8, phone="360-555-9003"),
        change("core", 12, "U", 8, balance=person(12)["balance"] * 40),
        change("bank", 33, "U", 9, email="moved33@example.net"),
        change("bank", 58, "D", 9),
        change("core", 61, "I", 8),
        change("bank", 62, "I", 9, phone=""),
    ]
