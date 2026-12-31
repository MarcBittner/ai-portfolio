"""Made-up engagements. Hours are sold at `rate` and cost the firm `cost` each."""

TODAY = "2026-11-02"


def _m(id, name, due, forecast, amount, accept, signed=False):
    return {"id": id, "name": name, "due": due, "forecast": forecast, "amount": amount, "accept": accept, "signed": signed}


def _x(id, what, hours):
    return {"id": id, "what": what, "hours": hours}


ENGAGEMENTS = {
    "m365": {
        "name": "Directory and mail move to Microsoft 365",
        "client": "Made-up client: a regional insurer",
        "kind": "fixed", "price": 186000, "rate": 185, "cost": 112, "target": 30,
        "spent": 690, "to_go": 560, "late_timecards": 2,
        "milestones": [
            _m("M1", "Identity design signed off", "2026-09-18", "2026-09-18", 46000, "Design review held, open points listed", True),
            _m("M2", "Pilot mailboxes moved", "2026-10-23", "2026-10-30", 46000, "50 users send and receive for five days"),
            _m("M3", "All mailboxes moved", "2026-11-20", "2026-12-04", 62000, ""),
            _m("M4", "Old servers retired", "2026-12-11", "2026-12-18", 32000, "No sign-ins to the old servers for two weeks"),
        ],
        "extra": [_x("X1", "Move 40 shared mailboxes nobody listed", 60), _x("X2", "Rebuild two scanner-to-mail relays", 24)],
        "risks": [{"what": "Legacy app still signs in against the old directory", "chance": 60, "money": 14000, "owner": "Technical lead"}],
    },
    "azure": {
        "name": "Data center to Azure",
        "client": "Made-up client: a parts distributor",
        "kind": "milestone", "price": 342000, "rate": 195, "cost": 121, "target": 32,
        "spent": 820, "to_go": 1040, "late_timecards": 0,
        "milestones": [
            _m("M1", "Landing zone built", "2026-09-30", "2026-09-30", 90000, "Policy scan passes", True),
            _m("M2", "First 30 servers moved", "2026-10-30", "2026-11-13", 96000, "Apps pass the client's smoke test"),
            _m("M3", "Remaining servers moved", "2026-12-18", "2027-01-15", 108000, "Apps pass the client's smoke test"),
            _m("M4", "Data center lease handed back", "2027-01-29", "2027-01-29", 48000, ""),
        ],
        "extra": [_x("X1", "Upgrade an unsupported database before the move", 140)],
        "risks": [
            {"what": "Lease ends before the last servers move", "chance": 35, "money": 60000, "owner": "Engagement manager"},
            {"what": "Backup restore not yet tested in Azure", "chance": 40, "money": 18000, "owner": ""},
        ],
    },
    "network": {
        "name": "Branch network and firewall refresh",
        "client": "Made-up client: a clinic group",
        "kind": "tm", "price": 120000, "rate": 175, "cost": 108, "target": 34,
        "spent": 410, "to_go": 320, "late_timecards": 3,
        "milestones": [
            _m("M1", "Site surveys", "2026-10-02", "2026-10-02", 0, "Survey sheet per site", True),
            _m("M2", "First six sites cut over", "2026-10-30", "2026-10-30", 0, "Site lead confirms phones and records system"),
        ],
        "extra": [_x("X1", "Add wireless at three sites", 48)],
        "risks": [{"what": "Carrier circuit for two sites not ordered", "chance": 50, "money": 9000, "owner": "Client IT"}],
    },
}
