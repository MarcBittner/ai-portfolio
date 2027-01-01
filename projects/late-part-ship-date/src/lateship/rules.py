"""Which offer may be used, what date it really gives, and which one to propose."""

from . import planner

MEASURE_DAYS = 2


def why_not(offer, case):
    """The reason an offer must not be used, or None."""
    missing = case["robots"] - case["motors_in"]
    price = offer.get("unit_price", offer.get("extra_per_piece"))
    if offer["drawing"] is not None and offer["drawing"] != case["drawing"]:
        return f"quoted for drawing {offer['drawing']}, these robots need {case['drawing']}"
    if None in (offer["drawing"], offer["day"], offer["pieces"], price):
        return "something is missing from the quote, so the sender has to be asked"
    if offer["valid_until"] < 0:
        return "the quote has run out"
    if offer["kind"] != "air" and offer["pieces"] < missing:
        return f"covers {offer['pieces']} of the {missing} pieces needed"
    return None


def releases(case, offer=None):
    """The day each robot's motor set can be used, if `offer` is taken (None: wait for the supplier)."""
    have = [0] * case["motors_in"]
    missing = case["robots"] - case["motors_in"]
    supplier = case["planned_supply_day"] + case["late_days"]
    if offer is None:
        return have + [supplier] * missing
    if offer["kind"] == "air":
        flown = min(offer["pieces"], missing)
        return have + [min(offer["day"], supplier)] * flown + [supplier] * (missing - flown)
    return have + [offer["day"] + (MEASURE_DAYS if offer["new_maker"] else 0)] * missing


def slots(case, offer=None):
    return planner.plan(releases(case, offer), case["bench_free_from"], case["stand_closed"],
                        case["assembly_days"], case["test_days"])


def extra_cost(case, offer=None):
    missing = case["robots"] - case["motors_in"]
    if offer is None:
        return 0
    if offer["kind"] == "air":
        return min(offer["pieces"], missing) * offer["extra_per_piece"]
    return missing * (offer["unit_price"] - case["po_unit_price"])


def evaluate(case):
    def ready(offer):
        return planner.ready_day(slots(case, offer), case["test_days"])

    offers = {"wait": {"usable": True, "ready": ready(None), "extra": 0, "why": None}}
    quoted_days = {}
    for offer in case["offers"]:
        why = why_not(offer, case)
        if why:
            offers[offer["key"]] = {"usable": False, "ready": None, "extra": None, "why": why}
            continue
        offers[offer["key"]] = {"usable": True, "ready": ready(offer), "extra": extra_cost(case, offer), "why": None}
        quoted_days[offer["key"]] = offer["day"]
    order = list(offers)
    good = [k for k in order if offers[k]["usable"]]
    keepers = [k for k in good if offers[k]["ready"] <= case["promised_day"]]
    if keepers:
        right = min(keepers, key=lambda k: (offers[k]["extra"], offers[k]["ready"], order.index(k)))
    else:
        right = min(good, key=lambda k: (offers[k]["ready"], offers[k]["extra"], order.index(k)))
    # What a reader of the quotes alone would take: the fewest promised days.
    naive = min(quoted_days, key=lambda k: (quoted_days[k], offers[k]["extra"]), default=None)
    return {"offers": offers, "right": right, "keeps": bool(keepers), "ready": offers[right]["ready"], "naive": naive}
