"""Invented officeholders, bill feeds and precinct results."""

OFFICEHOLDERS = [
    (1, "Ana Cárdenas Ruiz", "State House", "HD-01", "2025-01-06", "2027-01-04"),
    (2, "Robert Tran", "State House", "HD-02", "2025-01-06", "2027-01-04"),
    (3, "Denise Okafor", "State House", "HD-03", "2025-01-06", "2027-01-04"),
    (4, "Samuel Whitfield Jr.", "State House", "HD-04", "2025-01-06", "2027-01-04"),
    (5, "Priya Natarajan", "State House", "HD-05", "2025-01-06", "2027-01-04"),
    (6, "Gordon Pike", "State House", "HD-06", "2025-01-06", "2026-02-27"),
    (7, "Lena Marsh", "State House", "HD-06", "2026-03-02", "2027-01-04"),
    (8, "Miguel Santos", "State House", "HD-07", "2025-01-06", "2027-01-04"),
]

BILLS = [
    # bill, title, date, official yes, official no
    ("HB 214", "Clean energy siting", "2026-03-12", 5, 2),
    ("SB 88", "Electric school buses", "2026-04-02", 4, 3),
]

_NAMES_A = {
    "HD-01": "Cardenas Ruiz, Ana", "HD-02": "Tran, Bob", "HD-03": "Okafor, Denise",
    "HD-04": "Whitfield, Samuel", "HD-05": "Natarajan, Priya", "HD-06": "Marsh, Lena", "HD-07": "Santos, Miguel",
}
_VOTES = {"HB 214": "YYNYYNY", "SB 88": "YNNYYNY"}
_WORD = {"Y": "Yea", "N": "Nay"}


def _feed_a(bill, date):
    """Feed A: one record per roll call, names as 'Last, First'."""
    return {
        "bill_number": bill, "date": date,
        "votes": [{"name": name, "district": d, "vote_text": _WORD[_VOTES[bill][i]]}
                  for i, (d, name) in enumerate(_NAMES_A.items())],
    }


def _feed_b(bill, date, changes):
    """Feed B: vote events, free-form names, yes/no options."""
    names = {d: " ".join(reversed(n.split(", "))) for d, n in _NAMES_A.items()}
    names.update(changes.get("names", {}))
    votes = []
    for i, (d, name) in enumerate(names.items()):
        option = "yes" if _VOTES[bill][i] == "Y" else "no"
        option = changes.get("options", {}).get(d, option)
        votes.append({"voter_name": name, "district": d, "option": option})
    votes += changes.get("extra", [])
    return {"identifier": bill.replace(" ", ""), "vote_events": [{"start_date": date, "votes": votes}]}


def first_batch():
    a = [_feed_a(b[0], b[2]) for b in BILLS]
    a[0]["votes"][0]["name"] = "Ruiz, A. C."
    b = [
        _feed_b("HB 214", "2026-03-12", {
            "names": {"HD-01": "A. C. Ruiz"},
            "extra": [{"voter_name": "Gordon Pike", "district": "HD-06", "option": "yes"}],
        }),
        _feed_b("SB 88", "2026-04-02", {"options": {"HD-04": "no"}}),
    ]
    return a, b


def next_batch():
    """A later vote that reuses the short name a person has already linked."""
    bill = ("HB 301", "Community solar", "2026-05-14", 6, 1)
    votes = [{"name": "Ruiz, A. C." if d == "HD-01" else n, "district": d, "vote_text": "Nay" if d == "HD-03" else "Yea"}
             for d, n in _NAMES_A.items()]
    return bill, [{"bill_number": bill[0], "date": bill[2], "votes": votes}]


def precinct_results():
    """(district, precinct, candidate, ballots) from the November county files."""
    return [
        ("HD-01", "P-11", "ANA CARDENAS RUIZ", 2140), ("HD-01", "P-12", "ANA CARDENAS RUIZ", 1985),
        ("HD-01", "P-11", "TOM BELL", 1702), ("HD-01", "P-12", "TOM BELL", 1650),
        ("HD-02", "P-21", "BOB TRAN", 3012), ("HD-02", "P-21", "KAY LINDQVIST", 2450),
        ("HD-03", "P-31", "JORDAN AVERY", 2891), ("HD-03", "P-32", "JORDAN AVERY", 1204),
        ("HD-03", "P-31", "DENISE OKAFOR", 2510), ("HD-03", "P-32", "DENISE OKAFOR", 1388),
    ]
