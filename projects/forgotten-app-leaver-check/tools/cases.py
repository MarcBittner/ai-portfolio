"""The planted cases of each made-up firm, and the right answer for each account."""

from datetime import date, timedelta

# Apps a leaver usually has. Helpharbor is left out: its list cannot prove a closing time.
USUAL = ["Google Workspace", "Huddleline", "Rosterly", "Keyhollow"]


def _late(firm, k, person, apps, closed, case):
    for app in apps:
        firm.account(app, person, closed=k.utc(closed), result="late", case=case)


def firm_a(firm, k):
    # A new last name after a wedding: the app still has the old address. Open, and it runs a weekly export.
    maren = firm.leaver("Maren", "Oduya", "Denver", date(2026, 11, 20), former="maren.kjellberg@example.com")
    firm.leaver_apps(maren, USUAL + ["Pagecairn", "Vidrooms"])
    firm.account("Design Board", maren, state="active", email="maren.kjellberg@example.com",
                 name="Maren Kjellberg", number="", seen="2026-12-29T17:12:00Z", result="open", case="wedding")
    firm.jobs.append({"app": "Design Board", "account": "maren.kjellberg@example.com", "job": "Friday asset export",
                      "schedule": "every Friday", "last_run": "2027-01-01T13:00:00Z"})

    # HR told IT three days after the last day.
    rohan_day = date(2026, 12, 10)
    rohan = firm.leaver("Rohan", "Iyer", "Pune", rohan_day,
                        told=k.utc(k.local(rohan_day + timedelta(days=3), 10, 0, "Pune")))
    _late(firm, k, rohan, USUAL + ["Sprintpin", "Forgeyard"], k.local(date(2026, 12, 13), 11, 30, "Pune"), "told late")

    # The step was ticked and the app never confirmed. One list proves only that an account is closed today.
    dana = firm.leaver("Dana", "Whitford", "Calgary", date(2026, 10, 16))
    firm.leaver_apps(dana, USUAL)
    _late(firm, k, dana, ["Sprintpin"], k.local(date(2026, 10, 21), 9, 5, "Calgary"), "ticked")
    firm.ticks.append({"number": dana["number"], "app": "Sprintpin",
                       "at": k.utc(k.local(date(2026, 10, 16), 17, 40, "Calgary"))})
    firm.account("Helpharbor", dana, closed=k.utc(k.local(date(2026, 10, 16), 17, 45, "Calgary")),
                 result="time not proven", case="scim")

    # 11:40 PM in Pune on the last day is in time.
    ananya = firm.leaver("Ananya", "Rao", "Pune", date(2026, 11, 13))
    for app in USUAL:
        firm.account(app, ananya, closed=k.utc(k.local(date(2026, 11, 13), 23, 40, "Pune")), case="11:40 PM")

    # 20 minutes past midnight is late. The address then went to the successor.
    vikram = firm.leaver("Vikram", "Nair", "Pune", date(2026, 12, 4))
    _late(firm, k, vikram, USUAL, k.local(date(2026, 12, 5), 0, 20, "Pune"), "12:20 AM")
    gws = next(a for a in firm.accounts["Google Workspace"] if a["person"] == vikram["id"])
    gws["email"] = "left.vikram.nair@example.com"
    heir = firm.person("Nisha", "Menon", "Pune", other=vikram["work"], start=date(2026, 12, 7))
    firm.account("Google Workspace", heir, state="active", aliases=[vikram["work"]])
    firm.account("Huddleline", heir, state="active")
    firm.account("Seat Planner", vikram, state="active", number="", result="ask", truth="leaver",
                 case="address handed on")

    # The week in which Denver changes its clocks and Pune does not.
    cole = firm.leaver("Cole", "Brannigan", "Denver", date(2026, 11, 1), type="contractor")
    for app in USUAL:
        firm.account(app, cole, closed="2026-11-02T06:30:00Z", case="clock change")

    # Closed before the last day: someone could not work.
    sofia = firm.leaver("Sofia", "Lindqvist", "Calgary", date(2026, 11, 27))
    firm.leaver_apps(sofia, USUAL)
    firm.account("Leadloom", sofia, closed=k.utc(k.local(date(2026, 11, 25), 15, 0, "Calgary")),
                 result="early", case="early")

    # Two people with one name; the app knows only the name.
    gone = firm.leaver("Arjun", "Mehta", "Pune", date(2026, 12, 18))
    firm.leaver_apps(gone, USUAL)
    stays = firm.person("Arjun", "Mehta", "Denver", work="arjun.mehta2@example.com")
    firm.account("Google Workspace", stays, state="active")
    firm.account("Signflow", gone, state="active", email="", result="ask", case="two with one name")

    # A contractor who came back as an employee with a new number: still works here.
    first = firm.person("Lena", "Ortiz", "Denver", type="contractor", start=date(2025, 5, 5),
                        last_day=date(2026, 10, 15), told="2026-10-09T16:00:00Z", work="lena.ortiz@example.com")
    back = firm.person("Lena", "Ortiz", "Denver", start=date(2026, 11, 2), work="lena.ortiz@example.com",
                       personal=first["personal"])
    firm.account("Google Workspace", back, state="active")
    firm.account("Design Board", back, state="active", number=first["number"], case="came back")

    # Left twice. A work app was used under a private address.
    early = firm.person("Marcus", "Hale", "Denver", start=date(2024, 3, 4), last_day=date(2026, 2, 13),
                        told="2026-02-06T17:00:00Z", work="marcus.hale@example.com")
    twice = firm.leaver("Marcus", "Hale", "Denver", date(2026, 12, 11), start=date(2026, 6, 1),
                        work="marcus.hale@example.com", personal=early["personal"])
    firm.leaver_apps(twice, USUAL)
    firm.account("Sketchwire", twice, closed=k.utc(k.local(date(2026, 12, 11), 17, 5, "Denver")),
                 email=twice["personal"], number="", case="private address")

    # Suspended in Google, still open in an app with its own password.
    jonah = firm.leaver("Jonah", "Pratt", "Calgary", date(2026, 12, 11))
    firm.leaver_apps(jonah, USUAL + ["Vidrooms"])
    firm.account("Slotpick", jonah, state="active", seen="2026-12-15T19:44:00Z", result="open", case="own password")

    # A shared mailbox is no person, whoever set the account up.
    firm.shared.append(("events@example.com", "Office events"))
    firm.account("Slotpick", None, state="active", email="events@example.com", name="Marcus Hale",
                 case="shared mailbox")

    plain = [("Grace", "Okonkwo", "Denver", date(2026, 10, 2), ["Spendnest", "Chartdeck"]),
             ("Felix", "Moreau", "Calgary", date(2026, 10, 30), ["Pagecairn", "Screenreel"]),
             ("Priyanka", "Sethi", "Pune", date(2026, 11, 6), ["Forgeyard", "Nimbusgate"]),
             ("Kiran", "Dalvi", "Pune", date(2026, 12, 31), ["Forgeyard", "Pollsnap"])]
    for first_name, last_name, office, day, extra in plain:
        firm.leaver_apps(firm.leaver(first_name, last_name, office, day), USUAL + extra)


def firm_b(firm, k):
    """Written after the rules, and not used to change them. Some cases should beat them."""
    day = date(2026, 10, 9)
    ada = firm.leaver("Elizabeth", "Fontaine", "Calgary", day)
    firm.leaver_apps(ada, USUAL)
    # A nickname and a private address HR does not hold.
    firm.account("Sketchwire", ada, state="active", email="lizzie.f@mail.example", name="Liz Fontaine", number="",
                 result="open", case="nickname")
    firm.account("Mailsprout", ada, state="active", email="lizzie.f@mail.example", name="Liz Fontaine",
                 result="open", case="nickname")

    omar = firm.leaver("Omar", "Haddad", "Denver", date(2026, 10, 23))
    firm.leaver_apps(omar, USUAL)
    # An app Finance pays for under a descriptor no rule knows.
    firm.account("Screenreel", omar, state="active", result="open", case="unknown descriptor")

    lucia = firm.leaver("Lucia", "Ferreira", "Denver", date(2026, 11, 13))
    firm.leaver_apps(lucia, USUAL)
    firm.account("Signflow", lucia, state="active", name="L. Ferreira", email="", result="open", case="initial only")

    # The successor got the address and HR did not write it down.
    dev = firm.leaver("Devraj", "Kamat", "Pune", date(2026, 11, 20))
    firm.leaver_apps(dev, USUAL)
    heir = firm.person("Payal", "Bhat", "Pune", start=date(2026, 11, 23))
    firm.account("Design Board", heir, state="active", email=dev["work"], number="", case="handover not recorded")

    noel = firm.leaver("Noel", "Baptiste", "Calgary", date(2026, 11, 6), former="noel.marchand@example.com")
    firm.leaver_apps(noel, USUAL)
    firm.account("Vaultling", noel, state="active", email="noel.marchand@example.com", result="open", case="renamed")

    hana_day = date(2026, 12, 4)
    hana = firm.leaver("Hana", "Suzuki", "Denver", hana_day,
                       told=k.utc(k.local(hana_day + timedelta(days=4), 9, 0, "Denver")))
    _late(firm, k, hana, USUAL + ["Forgeyard"], k.local(date(2026, 12, 8), 10, 0, "Denver"), "told late")

    ravi = firm.leaver("Ravi", "Bendre", "Pune", date(2026, 12, 11))
    firm.leaver_apps(ravi, USUAL)
    _late(firm, k, ravi, ["Spendnest"], k.local(date(2026, 12, 12), 1, 5, "Pune"), "after midnight")
    firm.account("Seat Planner", ravi, state="active", result="open", case="stale list")

    # A working person with a leaver's name, in an app that knows only names.
    gone = firm.leaver("Chris", "Lowell", "Denver", date(2026, 12, 18))
    firm.leaver_apps(gone, USUAL)
    stays = firm.person("Chris", "Lowell", "Calgary", work="chris.lowell2@example.com")
    firm.account("Google Workspace", stays, state="active")
    firm.account("Signflow", stays, state="active", email="", case="namesake at work")

    wen = firm.leaver("Wen", "Zhao", "Calgary", date(2026, 12, 18))
    firm.leaver_apps(wen, USUAL)
    firm.account("Slotpick", wen, state="active", email=wen["personal"], number="", result="open", case="private")

    plain = [("Brynn", "Okafor", "Denver", date(2026, 10, 2), ["Vidrooms"]),
             ("Mateo", "Ruiz", "Denver", date(2026, 10, 16), ["Leadloom", "Pagecairn"]),
             ("Sunil", "Gadre", "Pune", date(2026, 11, 27), ["Forgeyard", "Nimbusgate"]),
             ("Ingrid", "Solberg", "Calgary", date(2026, 12, 23), ["Chartdeck"]),
             ("Tarun", "Oak", "Pune", date(2026, 12, 31), ["Sprintpin", "Pollsnap"])]
    for first_name, last_name, office, day, extra in plain:
        firm.leaver_apps(firm.leaver(first_name, last_name, office, day), USUAL + extra)


SETUP = {
    "b": {
        "seed": 991, "working": 244, "testlab_users": 128, "plant": firm_b,
        "no_list": ["Formhopper"], "cut_off": ["Testlab"], "stale": {"Seat Planner": "2026-12-02T09:00:00Z"},
        "card_text": {"Screenreel": "SR MEDIA LLC 8841"},
        "other_charges": [
            (date(2026, 5, 4), "PRAIRIE CATERING", "310.00"),
            (date(2026, 8, 19), "WEB SVCS *4471", "64.00"),
        ],
    },
    "a": {
        "seed": 20270104, "working": 247, "testlab_users": 131, "plant": firm_a,
        "no_list": ["Transcribly"], "cut_off": ["Testlab"], "stale": {"Uplight": "2026-11-18T09:00:00Z"},
        "other_charges": [
            (date(2026, 3, 9), "BYTE AND BREW CAFE DENVER", "84.20"),
            (date(2026, 9, 17), "DATAPOINT PARKING GARAGE", "210.00"),
            (date(2026, 10, 22), "PAYPRO *83821 SUBSCR", "149.00"),
            (date(2026, 11, 30), "OFFICE SNACKS CO PUNE", "132.75"),
        ],
    },
}
