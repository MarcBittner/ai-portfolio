"""May this planning table go to the S&OP meeting?"""

from .landing import money
from .pipeline import Result
from .rules import short


def gap(e: dict) -> str:
    what = {
        "item": f"{e['source_name']} item {short(e['item'] or '')} has no SKU",
        "mix_item": f"{e['source_name']} history item {short(e['item'] or '')} has no SKU",
        "pack": f"{e['source_name']} item {short(e['item'] or '')} has a pack size in doubt",
        "customer": f"{e['source_name']} customer {short(e['source_customer'] or '')} has no parent account",
        "mix": f"no history to split {e.get('customer_name')}, {e['family']}",
    }[e["kind"]]
    return f"${money(e['usd_cents'])} held: {what}"


def verdict(r: Result, tolerance: float) -> dict:
    """Ready when each control total is accounted for, no pack size is in doubt and the held part is small enough."""
    held = sum(abs(h["usd_cents"]) for h in r.held if h["reason"] != "left_out")
    gold = sum(abs(g["usd_cents"]) for g in r.gold)
    left = sum(abs(h["usd_cents"]) for h in r.held if h["reason"] == "left_out")
    base = held + gold
    # A held credit must not cancel a held sale, so the share uses absolute amounts.
    # Rounded for display only; the comparison is on whole cents.
    pct = 100 * held / base if base else 0.0
    blocks = []
    for t in r.tieout:
        if t["diff_qty"] or t["diff_amount"]:
            blocks.append(
                f"{t['name']}: {money(t['diff_amount'])} {t['currency']} and {t['diff_qty']:,} units of quantity "
                "are not accounted for."
            )
    packs = [e for e in r.exceptions if e["kind"] == "pack"]
    if packs:
        blocks.append(
            f"{len(packs)} pack size{'s' if len(packs) > 1 else ''} in doubt. "
            "Control totals can't catch a wrong pack size, so this blocks at any amount."
        )
    if pct > tolerance + 1e-9:
        blocks.append(
            f"{pct:.2f}% of value is held, with credits counted at full size. "
            f"The limit is {tolerance:g}%, set under Rules."
        )
    if not r.gold:
        blocks.append("The planning table is empty.")
    out = [p["name"] for p in r.periods if p["complete"]]
    if not out:
        blocks.append("No period is complete.")
    return {
        "ready": not blocks,
        "blocks": blocks,
        "held_usd": sum(h["usd_cents"] for h in r.held if h["reason"] != "left_out"),
        "gold_usd": sum(g["usd_cents"] for g in r.gold),
        "left_usd": left,
        "held_pct": round(pct, 2),
        "publishes": out,
        "gaps": [gap(e) for e in r.exceptions],
    }
