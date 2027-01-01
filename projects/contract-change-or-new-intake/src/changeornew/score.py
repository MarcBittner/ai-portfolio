"""Runs the 96 made-up requests through the flow file and counts each kind of fault apart."""

from functools import cache

from .world import CASES, World, rules_with, run

SHORT = {"neededBy": "date", "newTotalPrice": "price", "totalPrice": "price", "signerName": "signer",
         "counterpartyAddress": "address", "purpose": "purpose", "counterpartyName": "company",
         "earlierAgreement": "agreement", "changeDescription": "work", "workDescription": "work",
         "governingLaw": "law", "addedCost": "added"}
KINDS = ("wrong", "unwritten", "asked", "lawyer", "not_asked", "slipped")


def kept_aside(case):
    return int(case["id"]) % 4 == 0


def opened(result):
    if result is None:
        return "person"
    if result["open"] == "change":
        return f"change:{result['agreement']['reference']}"
    if result["open"] == "use_existing":
        return "use_existing:" + result["cover"]
    return result["open"]


def expected_values(case):
    pairs = (item.split("=", 1) for item in case["values"].split())
    return {key.removesuffix("_confirm"): value.replace("_", " ") for key, value in pairs}


def faults(case, result):
    got = opened(result)
    want_missing = set(case["missing"].split())
    want = expected_values(case)
    found = dict.fromkeys(KINDS, 0)
    found["wrong"] = int(got != case["open"])
    found["slipped"] = int(case["open"] == "new_services" and got.startswith("change:"))
    found["lawyer"] = int(case["lawyer"] == "yes" and got != "lawyer")
    right = got == case["open"]
    form = (result or {}).get("form") or []
    for fact in form:
        name, value = SHORT[fact["key"]], fact["value"]
        if name == "added":
            continue  # the hand answers do not record the added cost, so it is not scored
        if not value:
            found["asked"] += int(name not in want_missing)
            continue
        invented = name in want_missing
        if name == "price":
            # Where the wrong thing was opened, the hand answer may hold no price to compare.
            invented = invented or (value != want.get(name) and (right or name in want))
        if name == "date":
            # A month without a day is offered to the person, never taken as written.
            invented = invented or (fact["check"] == "written" and value != want.get(name))
        if name == "signer" and fact["from"] == "request":
            invented = invented or value.lower().removeprefix("their ") != want.get(name, "").lower()
        found["unwritten"] += int(invented)
    if right:
        handled = {SHORT[fact["key"]] for fact in form}
        found["not_asked"] = len(want_missing - handled)
    return found


@cache
def count(choice):
    rules = rules_with(choice)
    totals = {part: dict.fromkeys(KINDS, 0) | {"requests": 0} for part in ("written_with", "kept_aside", "all")}
    for case in CASES:
        found = faults(case, run(World(case, rules))["result"])
        for part in ("all", "kept_aside" if kept_aside(case) else "written_with"):
            totals[part]["requests"] += 1
            for kind in KINDS:
                totals[part][kind] += found[kind]
    return totals
