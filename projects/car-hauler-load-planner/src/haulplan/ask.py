"""One more car for a truck that is already planned: can it go, and if not, why and what would open it."""

from . import search
from .yard import for_search, late_days


def answer(yard, places, car, truck):
    """places: the truck's planned {place: car id}. Returns what the search found."""
    by_id = {c["id"]: c for c in yard["cars"]}
    planned = {stock: int(spot) for spot, stock in places.items()}
    cars = [*(by_id[stock] for stock in planned), car]
    sized = for_search(yard, cars)
    miles = max(yard["dealers"][c["dealer"]]["miles"] for c in cars)
    verdict = search.judge(sized, truck, miles)
    if verdict["fits"]:
        now = search.solve(sized, truck, minimise="moves", base=planned)
        moved = [stock for stock, spot in planned.items() if now[stock] != spot]
        return {"fits": True, "places": {str(n): stock for stock, n in now.items()}, "moved": moved}
    out = {"fits": False, "rule": verdict["rule"], "excess": verdict["excess"], "leave": None}
    # Leave one planned car behind: fewest late days, then the cheapest way round, then the latest promise.
    def price(stock):
        rest = {c["dealer"] for c in cars if c["id"] != stock}
        far = max(yard["dealers"][d]["miles"] for d in rest)
        return far * 2 * truck["dollars_per_mile"] + len(rest) * truck["dollars_per_stop"]

    order = sorted(planned, key=lambda s: by_id[s]["promised"], reverse=True)
    for stock in sorted(order, key=lambda s: (late_days(yard, by_id[s]), price(s))):
        rest = [c for c in cars if c["id"] != stock]
        sized = for_search(yard, rest)
        trial = search.judge(sized, truck, max(yard["dealers"][c["dealer"]]["miles"] for c in rest))
        if trial["fits"]:
            now = search.solve(sized, truck, minimise="moves", base=planned)
            out["leave"] = stock
            out["places"] = {str(n): s for s, n in now.items()}
            break
    return out
