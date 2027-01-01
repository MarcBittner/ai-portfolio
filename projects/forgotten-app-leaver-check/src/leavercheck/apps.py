"""One list of apps, joined from three sources that name things differently."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .files import Bundle

TODAY = date(2027, 1, 4)

# What the Google log calls an app, where it differs from the name IT uses.
LOG_NAMES = {
    "PollSnap": "Pollsnap", "Slotpick Scheduler": "Slotpick", "Sketchwire Whiteboard": "Sketchwire",
    "Formhopper Forms": "Formhopper", "Transcribly Notetaker": "Transcribly",
}
CARD_NAMES = [
    (r"HUDDLELINE", "Huddleline"), (r"ROSTERLY", "Rosterly"), (r"KEYHOLLOW", "Keyhollow"),
    (r"PAGECAIRN", "Pagecairn"), (r"SPENDNEST", "Spendnest"), (r"SPRINTPIN", "Sprintpin"),
    (r"VIDROOMS", "Vidrooms"), (r"FORGEYARD", "Forgeyard"), (r"HELPHARBOR", "Helpharbor"),
    (r"LEADLOOM", "Leadloom"), (r"GOOGLE \*GSUITE", "Google Workspace"), (r"SLOTPICK", "Slotpick"),
    (r"SKETCHWIRE", "Sketchwire"), (r"MSPROUT", "Mailsprout"), (r"DSGNBRD", "Design Board"),
    (r"SGNFLW", "Signflow"), (r"CHARTDECK", "Chartdeck"), (r"SCRNREEL", "Screenreel"),
    (r"SEATPLANNER", "Seat Planner"), (r"VLTLG", "Vaultling"), (r"TESTLAB", "Testlab"), (r"UPLIGHT", "Uplight"),
]
NOT_SOFTWARE = re.compile(r"\b(CAFE|PARKING|SNACKS|CATERING)\b")


def name_charge(description: str) -> str | None:
    return next((app for pattern, app in CARD_NAMES if re.search(pattern, description.upper())), None)


def months_back(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, min(day.day, 28))


def recent_charges(bundle: Bundle, months: int = 12) -> list[dict]:
    since = months_back(TODAY, months)
    return [c for c in bundle.charges if since <= c["date"] <= TODAY]


def app_list(bundle: Bundle, level: int, months: int = 12) -> dict[str, dict]:
    """level 1: behind the sign-in; 2: adds the Google log; 3: adds the card statement."""
    found = {r["app"]: {"how": "signin", "owner": r["owner"], "role": "who owns the app here"}
             for r in bundle.signin}
    if level >= 2:
        names = {u["primaryEmail"].lower(): u["name"]["fullName"]
                 for u in bundle.google_users if not u.get("suspended")}
        for event in sorted(bundle.token_events, key=lambda e: e["time"]):
            app = LOG_NAMES.get(event["app_name"], event["app_name"])
            entry = found.setdefault(app, {"how": "log", "owner": "Finance", "role": "who can say who pays for it"})
            if entry["owner"] == "Finance" and event["email"] in names:
                entry.update(owner=names[event["email"]], role="who first opened it with Google")
    if level >= 3:
        for charge in sorted(recent_charges(bundle, months), key=lambda c: c["date"]):
            app = name_charge(charge["description"])
            if not app:
                continue
            payer = {"owner": charge["card_holder"], "role": "whose card pays for it"}
            entry = found.setdefault(app, {"how": "card", **payer})
            if entry["how"] == "log":
                entry.update(payer)
    return found


def unnamed_charges(bundle: Bundle) -> tuple[list[dict], list[dict]]:
    """Charges no rule can name: (ask Finance, only looks like software)."""
    ask: dict[str, dict] = {}
    other: dict[str, dict] = {}
    for c in recent_charges(bundle):
        if name_charge(c["description"]):
            continue
        row = {"description": c["description"], "amount": c["amount_usd"], "date": c["date"].isoformat(),
               "card_holder": c["card_holder"]}
        (other if NOT_SOFTWARE.search(c["description"].upper()) else ask)[c["description"]] = row
    return list(ask.values()), list(other.values())


def monthly_price(bundle: Bundle, app: str) -> dict | None:
    """The price of one paid place a month, from the latest charge that states its places."""
    for charge in sorted(bundle.charges, key=lambda c: c["date"], reverse=True):
        memo = re.match(r"(\d+) seats, (monthly|yearly)", charge["memo"])
        if memo and name_charge(charge["description"]) == app:
            yearly = memo[2] == "yearly"
            price = Decimal(charge["amount_usd"]) / int(memo[1]) / (12 if yearly else 1)
            return {"monthly": float(price.quantize(Decimal("0.01"), ROUND_HALF_UP)), "yearly": yearly}
    return None
