import itertools
import math

BASE_WEEKS = 5
UPKEEP = 0.12  # engineer-weeks a week for each live one-off copy

CAPS = {
    "brand": {"name": "Partner branding", "oneoff": 2, "shared": 5, "setup": 0.3},
    "sso": {"name": "Single sign-on", "oneoff": 3, "shared": 7, "setup": 0.5},
    "pay": {"name": "Payment provider", "oneoff": 4, "shared": 9, "setup": 1.0},
    "policy": {"name": "Travel policy rules", "oneoff": 3, "shared": 8, "setup": 0.5},
    "invoice": {"name": "Invoices and reports", "oneoff": 2, "shared": 6, "setup": 0.5},
    "expense": {"name": "Expense export", "oneoff": 3, "shared": 7, "setup": 0.7},
}

PARTNERS = {
    "harbor": {"name": "Harbor Air", "due": 5, "needs": ["brand", "sso", "pay"]},
    "cedar": {"name": "Cedar Bank", "due": 13, "needs": ["brand", "sso", "policy", "invoice"]},
    "juniper": {"name": "Juniper Cards", "due": 20, "needs": ["brand", "pay", "expense", "invoice"]},
    "larkspur": {"name": "Larkspur Agency", "due": 26, "needs": ["brand", "sso", "policy", "expense"]},
    "quarry": {"name": "Quarry Union", "due": 32, "needs": ["brand", "sso", "pay", "policy", "invoice"]},
}


def plan(order, shared, engineers, reserve):
    """Partners are built one at a time in `order`; a shared part is built with the first partner that needs it."""
    if sorted(order) != sorted(PARTNERS):
        raise ValueError("order must list every partner once")
    unknown = set(shared) - set(CAPS)
    if unknown:
        raise ValueError(f"unknown capability: {', '.join(sorted(unknown))}")
    base = engineers * (1 - reserve / 100)
    week, copies, built, rows = 0.0, 0, set(), []
    for key in order:
        p = PARTNERS[key]
        work, first_time, new_copies = float(BASE_WEEKS), [], 0
        for c in p["needs"]:
            cap = CAPS[c]
            if c not in shared:
                work += cap["oneoff"]
                new_copies += 1
                continue
            if c not in built:
                built.add(c)
                first_time.append(cap["name"])
                work += cap["shared"]
            work += cap["setup"]
        speed = max(base - copies * UPKEEP, 0.25)
        week += work / speed
        copies += new_copies
        launch = math.ceil(week - 1e-9)
        rows.append({"id": key, "name": p["name"], "due": p["due"], "launch": launch,
                     "late": max(launch - p["due"], 0), "work": round(work, 1),
                     "speed": round(speed, 2), "builds": first_time})
    upkeep = copies * UPKEEP
    return {"rows": rows, "on_time": sum(not r["late"] for r in rows), "weeks_late": sum(r["late"] for r in rows),
            "done": rows[-1]["launch"], "copies": copies, "upkeep": round(upkeep, 2),
            "upkeep_share": min(round(100 * upkeep / base), 100)}


def best(order, engineers, reserve):
    """Every mix of one-off and shared: most partners on time, then fewest weeks late, then least upkeep."""
    mixes = (list(m) for n in range(len(CAPS) + 1) for m in itertools.combinations(CAPS, n))
    scored = ((m, plan(order, m, engineers, reserve)) for m in mixes)
    mix, result = min(scored, key=lambda s: (-s[1]["on_time"], s[1]["weeks_late"], s[1]["upkeep"], s[1]["done"]))
    return mix, result
