"""Made-up HR events, accounts and laptops of an imaginary 210-person software company."""

from datetime import date, timedelta

TODAY = date(2026, 3, 16)

# Working days from order to desk for a new laptop (customs included), and from a regional spare.
SHIPPING = {
    "US": (3, 2), "UK": (5, 2), "Netherlands": (6, 2), "Germany": (6, 2), "France": (6, 2),
    "Belgium": (6, 2), "Canada": (7, 3), "Australia": (12, 3), "Japan": (11, 3),
}


def _d(offset):
    return (TODAY + timedelta(days=offset)).isoformat()


def joiner(uid, name, country, start, account, mfa, device, ordered=None):
    return {"id": uid, "name": name, "country": country, "event": "join", "date": _d(start), "account": account,
            "mfa": mfa, "device": device, "ordered": None if ordered is None else _d(ordered)}


def leaver(uid, name, country, last, enabled, sessions, licences, apps, device):
    return {"id": uid, "name": name, "country": country, "event": "leave", "date": _d(last), "account": enabled,
            "sessions": sessions, "licences": licences, "apps": apps, "device": device}


def laptop(tag, os, state="with user", encrypted=True, seen=0):
    return {"tag": tag, "os": os, "state": state, "encrypted": encrypted, "seen": seen}


PEOPLE = [
    leaver("psingh", "Priya Singh", "UK", -3, True, True, ["Microsoft 365 E5"], ["Jira", "Salesforce"],
           laptop("LT-0412", "Windows", seen=1)),
    leaver("mbakker", "Milan Bakker", "Netherlands", -1, False, True, ["Microsoft 365 E3"], [],
           laptop("MB-0177", "macOS", seen=0)),
    leaver("jcole", "Jordan Cole", "US", 0, True, True, ["Microsoft 365 E3"], ["GitHub"],
           laptop("MB-0231", "macOS")),
    leaver("lmartin", "Lea Martin", "France", -9, False, False, ["Microsoft 365 E3", "Visio"], [],
           laptop("LT-0388", "Windows", state="returned")),
    leaver("kwong", "Kai Wong", "Australia", 4, True, True, ["Microsoft 365 E3"], ["Jira", "Zendesk"],
           laptop("LT-0459", "Windows")),
    joiner("asato", "Aiko Sato", "Japan", 4, False, False, None, ordered=-2),
    joiner("dweber", "Dana Weber", "Germany", 9, True, False, None, ordered=None),
    joiner("rnoor", "Rami Noor", "Canada", 1, True, False, laptop("LT-0501", "Windows")),
    joiner("cpeeters", "Chloe Peeters", "Belgium", 8, False, False, None, ordered=-1),
    joiner("tnguyen", "Tess Nguyen", "US", 2, True, True, laptop("MB-0302", "macOS", encrypted=False)),
    joiner("oevans", "Owen Evans", "UK", 14, True, True, laptop("LT-0507", "Windows")),
]
