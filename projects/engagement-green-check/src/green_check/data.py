# All made up: an imaginary mid-size freight broker.
def _m(id, name, owner, due, forecast, says, done, tests, signoff, used, est, sow, after=""):
    return {"id": id, "name": name, "owner": owner, "due": due, "forecast": forecast, "says": says,
            "done": done, "tests": tests, "signoff": signoff, "used": used, "est": est,
            "sow": sow, "after": after}


SAMPLE = {
    "today": "2026-11-13",
    "sow": {
        "S1": "Order and rate data in one queryable store",
        "S2": "Agent that reads quote emails and drafts a price",
        "S3": "Dispatcher screen to approve drafts",
        "S4": "Weekly margin report",
    },
    "milestones": [
        _m("M1", "Discovery workshops and success measures", "Priya", "2026-10-16", "2026-10-16", "green", 100, "pass", True, 38, 40, "S1"),
        _m("M2", "Data store loaded from the order system", "Sam", "2026-11-06", "2026-11-06", "green", 100, "none", False, 66, 60, "S1", "M1"),
        _m("M3", "Quote-reading agent", "Sam", "2026-11-20", "2026-12-02", "green", 45, "none", False, 70, 90, "S2", "M2"),
        _m("M4", "Dispatcher approval screen", "Lee", "2026-11-27", "2026-11-27", "green", 30, "none", False, 16, 50, "S3", "M3"),
        _m("M5", "Slack alerts for late loads", "", "2026-12-04", "2026-12-04", "green", 0, "none", False, 0, 20, ""),
    ],
}
