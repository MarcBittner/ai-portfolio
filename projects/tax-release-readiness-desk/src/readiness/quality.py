"""Client obligations, the release gate, exceptions and the measures taken across releases."""
from datetime import date

from .billing import BUILDS
from .checks import CHECKS

RELEASE_DATE = date(2026, 11, 2)

# check=None means nothing tests the obligation yet; "regression" names a check that a past escape can add.
OBLIGATIONS = [
    {"id": "bills", "tier": 1, "obligation": "Every bill on the tax roll is correct to the cent",
     "risk": "Wrong bills must be reissued to every affected taxpayer", "outcome": "4 of 4 reference bills match",
     "check": "bills"},
    {"id": "discounts", "tier": 1, "obligation": "Taxpayers get the early-payment discount through its last day",
     "risk": "Overcharges on the busiest day of each month", "outcome": "Every window edge matches",
     "check": "discounts"},
    {"id": "posting", "tier": 1, "obligation": "Each payment posts once and ties to the bank deposit",
     "risk": "Collector cannot balance the day or distribute funds", "outcome": "Ledger equals deposit",
     "check": "posting"},
    {"id": "liens", "tier": 1, "obligation": "A paid parcel is never offered in the lien sale",
     "risk": "A lien sold on paid property", "outcome": "No paid parcel listed", "check": None,
     "regression": "liens"},
    {"id": "assistant", "tier": 2, "obligation": "The AI help assistant states the amount and deadline billing states",
     "risk": "Taxpayer pays the wrong amount or late", "outcome": "3 of 3 answers match",
     "check": "assistant"},
    {"id": "peak", "tier": 2, "obligation": "Online payment stays usable on a discount deadline day",
     "risk": "Taxpayers miss a discount because the portal is slow", "outcome": "95% of payments under 3 seconds",
     "check": None},
]

ESCAPES = [
    {"id": "liens", "release": "2026.09", "severity": "serious",
     "what": "A parcel paid on the last day was listed for the lien sale",
     "cause": "No test paid a parcel and then built the lien list"},
]

HISTORY = [
    {"release": "2026.07", "caught": 9, "reached_clients": 2, "serious": 1},
    {"release": "2026.08", "caught": 11, "reached_clients": 1, "serious": 0},
    {"release": "2026.09", "caught": 8, "reached_clients": 2, "serious": 1},
    {"release": "2026.10", "caught": 13, "reached_clients": 1, "serious": 0},
]


class Refused(ValueError):
    pass


def review_exception(exception, results):
    row = results.get(exception["obligation"])
    if row is None:
        raise Refused("Unknown obligation.")
    if row["status"] == "met":
        raise Refused("That obligation is already met, so there is nothing to except.")
    if row["tier"] == 1:
        raise Refused("Tier 1 obligations protect money and property. They cannot be excepted.")
    if exception["owner"].strip().casefold() == exception["approver"].strip().casefold():
        raise Refused("The approver must be someone other than the owner.")
    if len(exception["reason"].strip()) < 15 or not exception["owner"].strip() or not exception["approver"].strip():
        raise Refused("Give an owner, an approver and a reason of at least 15 characters.")
    if exception["follow_up"] <= RELEASE_DATE:
        raise Refused(f"The follow-up date must be after the release date, {RELEASE_DATE:%b %d, %Y}.")


def evaluate(build, added, exceptions):
    if build not in BUILDS:
        raise Refused("Unknown build.")
    results = {}
    for row in OBLIGATIONS:
        check = row["check"] or (row.get("regression") if row["id"] in added else None)
        cases = CHECKS[check](build) if check else []
        status = "no test" if not check else "met" if all(c["ok"] for c in cases) else "failed"
        public = {k: row[k] for k in ("id", "tier", "obligation", "risk", "outcome")}
        results[row["id"]] = public | {"status": status, "cases": cases, "exception": None}
    for exception in exceptions:
        review_exception(exception, results)
        results[exception["obligation"]]["exception"] = exception
    blockers = [r for r in results.values() if r["status"] != "met" and not r["exception"]]
    total = sum(h["caught"] + h["reached_clients"] for h in HISTORY)
    return {
        "build": build,
        "release_date": RELEASE_DATE.isoformat(),
        "decision": "Hold" if blockers else "Go with exception" if exceptions else "Go",
        "blockers": [{"id": r["id"], "obligation": r["obligation"], "status": r["status"]} for r in blockers],
        "obligations": list(results.values()),
        "escapes": [e | {"covered": e["id"] in added} for e in ESCAPES],
        "history": HISTORY,
        "measures": {
            "covered": sum(r["status"] != "no test" for r in results.values()),
            "obligations": len(results),
            "containment": round(100 * sum(h["caught"] for h in HISTORY) / total),
            "serious_reached": sum(h["serious"] for h in HISTORY),
            "open_actions": sum(e["id"] not in added for e in ESCAPES),
        },
    }
