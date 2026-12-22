"""Four weeks of invented support tickets from 911 centers, with what a person did about each."""
import random

WEEKS = 4
CENTERS = ["Harlow County 911", "Bay Ridge Dispatch", "North Fork ECC", "Cedar Valley 911",
           "Stonebridge Regional", "Pine Hollow PSAP", "Lakeshore Communications", "Mesa Point 911"]

CATEGORIES = {
    "location": ("Caller location not showing on the map", 35),
    "login": ("Dispatcher cannot sign in", 12),
    "alarm": ("Duplicate alarm events", 20),
    "status": ("Where is our onboarding?", 15),
    "training": ("Training and feature requests", 120),
}

ACTIONS = {
    "reissue_token": "Reissue the map integration token",
    "enable_feed": "Turn on the location feed",
    "unlock_account": "Unlock the dispatcher account",
    "merge_events": "Merge the duplicate events",
    "send_status": "Send the onboarding status",
    "escalate": "Hand to a person",
}

# (category, case, count, what the person did)
MIX = [
    ("location", "token_expired", 18, "reissue_token"),
    ("location", "feed_off", 9, "enable_feed"),
    ("location", "no_agreement", 5, "escalate"),
    ("location", "live", 5, "escalate"),
    ("location", "odd", 2, "escalate"),
    ("login", "locked", 36, "unlock_account"),
    ("login", "repeat", 3, "escalate"),
    ("login", "departed", 5, "escalate"),
    ("login", "live", 3, "escalate"),
    ("alarm", "duplicate", 23, "merge_events"),
    ("alarm", "live", 3, "escalate"),
    ("alarm", "odd", 2, "escalate"),
    ("status", "normal", 20, "send_status"),
    ("training", "request", 14, "escalate"),
]

TEXT = {
    ("location", "token_expired"): "Since this morning our map shows no caller location from your feed.",
    ("location", "feed_off"): "We cannot see caller location in the new console. Can you switch it on?",
    ("location", "no_agreement"): "Please turn on caller location for our neighbouring district as well.",
    ("location", "live"): "Caller on the line right now and no location on the map. Need help immediately.",
    ("location", "odd"): "Location pins are landing about a mile off for one carrier.",
    ("login", "locked"): "A dispatcher is locked out after too many password attempts.",
    ("login", "repeat"): "A dispatcher is locked out again, the third time this week. Something is wrong.",
    ("login", "departed"): "Can you unlock the account for a dispatcher who left us last month? We still need it.",
    ("login", "live"): "Console locked during an active call. Units are waiting on the address.",
    ("alarm", "duplicate"): "The same smoke alarm came through three times within a minute.",
    ("alarm", "live"): "Panic alarm repeating while units are en route. Is it one event or two?",
    ("alarm", "odd"): "Two alarms at one address, different units. Are these duplicates?",
    ("status", "normal"): "What is left before our center can go live?",
    ("training", "request"): "Could someone train our night shift and add a shift report?",
}


def record(case: str) -> dict:
    return {
        "token": "expired" if case == "token_expired" else "valid",
        "location_feed": "off" if case in ("feed_off", "no_agreement") else "on",
        "sharing_agreement": "not signed" if case == "no_agreement" else "signed",
        "staff_list": "left the center" if case == "departed" else "active",
        "duplicate_window": "same address, same unit" if case == "duplicate" else "no match",
    }


def tickets() -> list[dict]:
    rows = [(c, k, did) for c, k, n, did in MIX for _ in range(n)]
    random.Random(7).shuffle(rows)
    return [{"id": f"T-{i + 101}", "week": i % WEEKS + 1, "center": CENTERS[i % len(CENTERS)], "category": c,
             "text": TEXT[(c, k)], "record": record(k), "person_did": did} for i, (c, k, did) in enumerate(rows)]


TICKETS = tickets()
