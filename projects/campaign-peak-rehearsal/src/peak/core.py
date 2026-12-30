"""Campaign-day load model for an online store: which part gives first, what it costs, which fixes hold."""

from itertools import combinations
from math import ceil

# key: (name, driver, calls per driver, default capacity per minute, waits at checkout)
PARTS = {
    "storefront": ("Storefront pages", "visits", 6.0, 45000, True),
    "cart": ("Cart service", "visits", 0.5, 5200, True),
    "checkout": ("Checkout", "orders", 1.5, 700, True),
    "payments": ("Payment processor", "orders", 1.1, 600, True),
    "inventory": ("Inventory lookup", "visits", 1.2, 9000, True),
    "oms": ("Order management", "orders", 1.0, 420, True),
    "erp": ("ERP posting", "orders", 1.0, 150, True),
    "wms": ("Warehouse intake", "orders", 1.0, 200, False),
}

# key: (label, part, capacity factor, calls factor, takes it off the checkout path, weeks, $ per month, build or buy)
FIXES = {
    "page_cache": ("Serve product and campaign pages from the edge cache", "storefront", 1.0, 0.25, False, 2, 900, "buy"),
    "cart_scale": ("Scale the cart service out and warm it before the send", "cart", 2.0, 1.0, False, 1, 1200, "build"),
    "checkout_scale": ("Make checkout stateless and add instances", "checkout", 2.0, 1.0, False, 4, 1500, "build"),
    "second_psp": ("Add a second payment processor with failover", "payments", 1.8, 1.0, False, 5, 800, "buy"),
    "stock_cache": ("Answer stock checks from a cached availability count", "inventory", 1.0, 0.3, False, 3, 600, "build"),
    "oms_queue": ("Accept the order, then hand it to order management by queue", "oms", 1.0, 1.0, True, 4, 400, "build"),
    "erp_queue": ("Post to the ERP from a queue, not inside checkout", "erp", 1.0, 1.0, True, 3, 300, "build"),
    "wms_batch": ("Send warehouse orders in batches", "wms", 2.5, 1.0, False, 2, 200, "build"),
}

DEFAULTS = {"visits": 1500, "surge": 6.0, "peak_minutes": 30, "conversion": 3.0, "order_value": 85.0, "weeks": 8}
RAMP, TAIL, TAIL_SHARE = 5, 60, 0.35
DRAIN_LIMIT_MIN = 240
LOSS_LIMIT = 0.005


def profile(visits, surge, peak_minutes):
    """Visits per minute: a ramp after the send, the peak, then an hour at a share of it."""
    top = visits * surge
    ramp = [visits + (top - visits) * (i + 1) / RAMP for i in range(RAMP)]
    return ramp + [top] * peak_minutes + [max(visits, top * TAIL_SHARE)] * TAIL


def simulate(inputs, fixes=(), capacity=None):
    p = {**DEFAULTS, **inputs}
    caps = {k: v[3] for k, v in PARTS.items()} | (capacity or {})
    calls = {k: v[2] for k, v in PARTS.items()}
    waits = {k: v[4] for k, v in PARTS.items()}
    for f in fixes:
        _, part, cap_x, calls_x, off_path, *_ = FIXES[f]
        caps[part] *= cap_x
        calls[part] *= calls_x
        waits[part] = waits[part] and not off_path
    conv = p["conversion"] / 100
    backlog = {k: 0.0 for k in PARTS if not waits[k]}
    worst_backlog = dict(backlog)
    peak_load = {k: 0.0 for k in PARTS}
    offered = taken = 0.0
    series = []

    for visits in profile(p["visits"], p["surge"], p["peak_minutes"]):
        demand = {"visits": visits, "orders": visits * conv}
        load = {k: demand[PARTS[k][1]] * calls[k] / caps[k] for k in PARTS}
        worst = max((load[k] for k in PARTS if waits[k]), default=0.0)
        share = min(1.0, 1 / worst) if worst else 1.0
        orders = demand["orders"] * share
        offered += demand["orders"]
        taken += orders
        for k in PARTS:
            peak_load[k] = max(peak_load[k], load[k])
        for k in backlog:
            backlog[k] = max(0.0, backlog[k] + orders * calls[k] - caps[k])
            worst_backlog[k] = max(worst_backlog[k], backlog[k])
        series.append({"offered": round(demand["orders"], 1), "taken": round(orders, 1)})

    normal = p["visits"] * conv
    parts = []
    for k, (name, *_) in PARTS.items():
        row = {"id": k, "name": name, "waits": waits[k], "peak_load": round(peak_load[k], 2), "capacity": round(caps[k])}
        if k in backlog:
            spare = caps[k] - normal * calls[k]
            left = backlog[k]
            row["backlog"] = round(worst_backlog[k])
            row["drain_minutes"] = 0 if not left else (ceil(left / spare) if spare > 0 else None)
        parts.append(row)

    lost = offered - taken
    over = sorted((x for x in parts if x["waits"] and x["peak_load"] > 1), key=lambda x: -x["peak_load"])
    slow = [x for x in parts if not x["waits"] and (x["drain_minutes"] is None or x["drain_minutes"] > DRAIN_LIMIT_MIN)]
    holds = lost <= offered * LOSS_LIMIT and not slow
    # Largest surge the checkout path takes without turning anyone away.
    path = [caps[k] / (p["visits"] * (1 if PARTS[k][1] == "visits" else conv) * calls[k]) for k in PARTS if waits[k] and calls[k] and conv]
    return {
        "holds": holds,
        "max_surge": round(min(path), 2) if path else None,
        "orders_offered": round(offered),
        "orders_lost": round(lost),
        "revenue_lost": round(lost * p["order_value"]),
        "first_to_break": over[0]["name"] if over else None,
        "late": [x["name"] for x in slow],
        "parts": parts,
        "series": series,
    }


def cheapest(inputs, capacity=None):
    """Every combination of fixes that fits the weeks available; the least monthly cost, then the fewest weeks, that holds.
    When none holds, the combination that loses the fewest orders."""
    weeks_left = {**DEFAULTS, **inputs}["weeks"]
    best = closest = None
    for n in range(len(FIXES) + 1):
        for combo in combinations(FIXES, n):
            weeks = sum(FIXES[f][5] for f in combo)
            if weeks > weeks_left:
                continue
            cost = sum(FIXES[f][6] for f in combo)
            r = simulate(inputs, combo, capacity)
            key = (cost, weeks, len(combo))
            if r["holds"] and (best is None or key < best[0]):
                best = (key, combo)
            miss = (len(r["late"]), r["orders_lost"], *key)
            if closest is None or miss < closest[0]:
                closest = (miss, combo)
    key, combo = best or closest
    return {"holds": best is not None, "fixes": list(combo), "weeks": sum(FIXES[f][5] for f in combo), "monthly": sum(FIXES[f][6] for f in combo)}


def note(inputs, fixes, result):
    p = {**DEFAULTS, **inputs}
    lines = [
        f"Campaign readiness: {p['surge']:g}x normal traffic for {p['peak_minutes']} minutes.",
        "Verdict: " + ("the store holds." if result["holds"] else "not ready."),
        f"Orders turned away: {result['orders_lost']:,} of {result['orders_offered']:,} (${result['revenue_lost']:,}).",
    ]
    if result["first_to_break"]:
        lines.append(f"Gives first: {result['first_to_break']}.")
    if result["late"]:
        lines.append(f"Behind for more than {DRAIN_LIMIT_MIN // 60} hours: {', '.join(result['late'])}.")
    if fixes:
        weeks = sum(FIXES[f][5] for f in fixes)
        lines.append(f"Work before the send ({weeks} engineer-team weeks, ${sum(FIXES[f][6] for f in fixes):,} a month):")
        lines += [f"- {FIXES[f][0]} ({FIXES[f][7]}, {FIXES[f][5]} wk)" for f in fixes]
    lines.append("Figures are made up for a demonstration; load test before relying on any capacity.")
    return "\n".join(lines)
