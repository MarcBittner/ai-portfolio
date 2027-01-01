"""The sentence to read aloud and the actions, put together by code from the steps. No language model."""

from __future__ import annotations

from .world import STORES

SHARES = ((0.25, "a quarter"), (1 / 3, "a third"), (0.5, "half"), (2 / 3, "two thirds"), (0.75, "three quarters"))
PHRASES = {
    "shelf": "an empty shelf",
    "promo": "a promotion that ended",
    "price": "a higher price",
    "demand": "shoppers wanting less",
    "counting": "only the way it is counted",
}
NEEDS = {
    "stock_file": ("the stock file for this store is missing", "the store's daily stock file"),
    "young": ("the product is younger than the weeks counted as normal",
              "a choice of normal weeks in which it was already on sale"),
    "same_days": ("promotion and empty shelf fell on the same days",
                  "one week of the same promotion with the shelf filled"),
    "too_few_days": ("too few ordinary days with stock", "more days with stock and without promotion"),
}
NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def money(usd: float) -> str:
    return f"${abs(usd):,.0f}"


def share_words(part: float) -> str:
    near, words = min(SHARES, key=lambda s: abs(s[0] - part))
    if part > 0.9:
        return "Nearly all"
    return f"About {words}" if abs(near - part) <= 0.06 else f"About {round(part * 100)} percent"


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _count(n: int, thing: str) -> str:
    return f"{NUMBERS[n] if n < len(NUMBERS) else n} {thing}{'' if n == 1 else 's'}"


def _shelf_focus(parts: list[dict]) -> tuple[str, list[dict]] | None:
    """The store that lost the most to its shelf, and the products that make up most of that loss."""
    lost: dict[str, float] = {}
    for p in parts:
        if not p["why"]:
            lost[p["s"]] = lost.get(p["s"], 0) + max(0.0, -p["shelf"])
    if not lost or max(lost.values()) <= 0:
        return None
    store = max(lost, key=lost.get)
    short = [p for p in parts if p["s"] == store and not p["why"] and p["shelf"] < 0]
    ranked = sorted(short, key=lambda p: p["shelf"])
    picked, total = [], 0.0
    for p in ranked:
        picked.append(p)
        total -= p["shelf"]
        if total >= 0.8 * lost[store]:
            break
    return store, picked


def sentence(result: dict) -> str:
    steps = {s["key"]: s for s in result["steps"]}
    change = result["after"] - result["before"]
    drop = -change
    pct = abs(change) / result["before"] * 100
    out = [f"The three reports show sales {'down' if change < 0 else 'up'} {pct:.0f} percent, {money(change)}."]
    causes = sorted((k for k in PHRASES if steps[k]["usd"] < 0), key=lambda k: steps[k]["usd"])
    if drop > 0 and causes:
        top = causes[0]
        part = -steps[top]["usd"] / drop
        words = f"{share_words(part)} of that was {PHRASES[top]}"
        focus = _shelf_focus(result["parts"]) if top == "shelf" else None
        if focus:
            store, products = focus
            days = max(p["empty_days"] for p in products)
            words += (f": {_count(len(products), 'product')} could not be bought for up to "
                      f"{days} days in the {STORES[store]}")
        out.append(words + ".")
    demand, base = steps["demand"], result["comparable_before"]
    chance = demand["low"] <= 0 <= demand["high"]
    verb = "fell" if demand["usd"] < 0 else "rose"
    out.append(f"Shoppers' demand {verb} about {abs(demand['usd']) / base * 100:.0f} percent"
               + (", and that may be chance." if chance else ", more than chance would give."))
    if steps["cannot"]["usd"]:
        out.append(f"For {money(steps['cannot']['usd'])} of the change the causes cannot be told apart.")
    return " ".join(out)


def actions(result: dict, names: dict) -> list[dict]:
    """At most three, largest dollars first, each tied to one step that took sales away."""
    steps = {s["key"]: s for s in result["steps"]}
    parts = [p for p in result["parts"] if not p["why"]]
    found = []

    def worst(key: str, n: int = 3) -> list[str]:
        totals: dict[str, float] = {}
        for p in parts:
            totals[p["sku"]] = totals.get(p["sku"], 0) + p[key]
        return [names[k] for k, v in sorted(totals.items(), key=lambda kv: kv[1])[:n] if v < 0]

    focus = _shelf_focus(result["parts"])
    if steps["shelf"]["usd"] < 0 and focus:
        store, products = focus
        days = max(p["empty_days"] for p in products)
        found.append(("shelf", steps["shelf"]["usd"],
                      f"Hold {days} more days of stock of {_listed([names[p['sku']] for p in products])} "
                      f"for the {STORES[store]} before the next promotion."))
    if steps["promo"]["usd"] < 0 and worst("promo"):
        found.append(("promo", steps["promo"]["usd"],
                      f"Decide whether to run the promotion again on {_listed(worst('promo'))}."))
    if steps["price"]["usd"] < 0 and worst("price"):
        found.append(("price", steps["price"]["usd"],
                      f"Put the price of {_listed(worst('price', 2))} on the agenda: keep it, or take the rise back."))
    if steps["demand"]["usd"] < 0 and worst("demand"):
        what = f"Find out why shoppers wanted less of {_listed(worst('demand', 2))}: product page, reviews, rivals."
        if steps["demand"]["high"] > 0:
            what = f"Watch {_listed(worst('demand', 2))} for four more weeks before acting: the fall may be chance."
        found.append(("demand", steps["demand"]["usd"], what))
    if steps["cannot"]["usd"] < 0:
        needs = sorted({NEEDS[p["why"]][1] for p in result["parts"] if p["why"]})
        found.append(("cannot", steps["cannot"]["usd"], f"Get what would settle the open part: {_listed(needs)}."))
    found.sort(key=lambda f: f[1])
    return [{"step": k, "usd": usd, "text": text} for k, usd, text in found[:3]]
