"""Sample: today is January 11, 2027. RIDGE needs 21 days for a trip and holds its CRLs by hand, both until February 9.
The outer CA ends April 20. CEDAR-OUT ends March 2, FLINT-IN June 15."""

import json
from datetime import date, timedelta
from pathlib import Path

from darksite.network import NetworkIn, load
from darksite.work import Order, Settings, Step, by_end_date, plan, simulate

RAW = json.loads((Path(__file__).parent.parent / "src/darksite/sample.json").read_text())
END = date(2027, 7, 10)


def network(**ridge):
    raw = json.loads(json.dumps(RAW))
    next(s for s in raw["sites"] if s["name"] == "RIDGE").update({k: v for k, v in ridge.items() if k == "lead_days"})
    for g in raw["gateways"]:
        if g["site"] == "RIDGE" and "crl_by" in ridge:
            g["crl_by"] = ridge["crl_by"]
    return load(NetworkIn(**raw))


NET, S = network(), Settings()


def trips(orders):
    return [o.day for o in orders if o.site == "RIDGE"]


def test_with_no_work_each_site_goes_dark_on_its_own_day():
    got = simulate(NET, [], S)
    assert {s: spans[0]["from"] for s, spans in got.dark.items()} == {
        "CEDAR": date(2027, 3, 2),
        "FLINT": date(2027, 4, 20),
        "RIDGE": date(2027, 2, 9),
    }
    assert got.dark["RIDGE"][0]["until"] is None
    assert got.dark["RIDGE"][0]["days"] == (END - date(2027, 2, 9)).days


def test_renewing_by_end_date_locks_the_remote_sites_out():
    orders = by_end_date(NET, S)
    got = simulate(NET, orders, S)
    # CEDAR-OUT is renewed in time, but its new certificate ends with the CA. April 6, 14 days before the CA ends,
    # the hub gets a certificate of the new CA. No other site trusts it, and the tunnel was the only way in.
    assert got.dark["CEDAR"][0]["from"] == got.dark["FLINT"][0]["from"] == date(2027, 4, 6)
    assert got.dark["CEDAR"][0]["until"] is None
    assert "does not trust" in got.dark["FLINT"][0]["why"]
    assert any("only way in" in why for why in got.blocked.values())
    assert got.dark["RIDGE"][0]["from"] == date(2027, 2, 9)


def test_the_plan_keeps_every_site_up():
    orders = plan(NET, S)
    got = simulate(NET, orders, S)
    assert got.days_dark() == 0 and not got.blocked


def test_the_order_of_a_new_CA_is_hub_trust_then_sites_then_hub_certificate():
    orders = plan(NET, S)
    where = [
        (o.day, o.site, s.kind, s.target)
        for o in orders
        for s in o.steps
        if s.target in ("outer", "HUB-OUT", "CEDAR-OUT", "FLINT-OUT") or (s.target == "RIDGE-OUT" and s.ca == "OUTER-CA-2")
    ]
    assert where == [
        (date(2027, 1, 18), "HUB", "ca", "outer"),
        (date(2027, 1, 18), "HUB", "trust", "HUB-OUT"),
        (date(2027, 1, 19), "CEDAR", "trust", "CEDAR-OUT"),
        (date(2027, 1, 19), "CEDAR", "cert", "CEDAR-OUT"),
        (date(2027, 1, 20), "FLINT", "trust", "FLINT-OUT"),
        (date(2027, 1, 20), "FLINT", "cert", "FLINT-OUT"),
        (date(2027, 2, 2), "RIDGE", "trust", "RIDGE-OUT"),
        (date(2027, 2, 2), "RIDGE", "cert", "RIDGE-OUT"),
        (date(2027, 2, 3), "HUB", "cert", "HUB-OUT"),
    ]


def test_the_trips_follow_the_CRLs():
    # 7 days before February 9, then each 30 - 7 = 23 days until the last CRL reaches past July 10.
    assert trips(plan(NET, S)) == [date(2027, 2, 2) + timedelta(days=23 * n) for n in range(7)]
    # 60 days: every 53 days. February 2, March 27, May 19 (until July 18).
    assert trips(plan(NET, Settings(crl_days=60))) == [date(2027, 2, 2), date(2027, 3, 27), date(2027, 5, 19)]


def test_a_site_that_loads_its_own_CRLs_needs_one_trip_for_the_new_CA():
    net = network(crl_by="itself")
    orders = plan(net, S)
    # The old CA ends April 20. 7 days to spare, and the hub certificate comes the day after the trip.
    assert trips(orders) == [date(2027, 4, 12)]
    assert simulate(net, orders, S).days_dark() == 0


def test_a_trip_that_cannot_come_in_time_leaves_the_shortest_gap():
    net = network(lead_days=40)
    got = simulate(net, plan(net, S), S)
    # January 11 plus 40 days is February 20. RIDGE is still dark on the morning of that day.
    assert [(d["from"], d["until"]) for d in got.dark["RIDGE"]] == [(date(2027, 2, 9), date(2027, 2, 21))]


def test_moving_the_first_trip_past_the_CRL_or_dropping_it():
    orders = plan(NET, S)
    first = next(o for o in orders if o.site == "RIDGE")
    late = sorted((Order(o.id, date(2027, 2, 12), o.site, o.steps) if o is first else o for o in orders), key=lambda o: o.day)
    got = simulate(NET, late, S)
    # The hub got its new certificate on February 3, before RIDGE trusted the new CA.
    assert got.dark["RIDGE"][0]["from"] == date(2027, 2, 3)
    assert got.dark["RIDGE"][0]["until"] == date(2027, 2, 13)


def test_work_that_cannot_be_done_says_why():
    cert = Order("X-1", date(2027, 1, 12), "CEDAR", (Step("cert", "CEDAR-OUT", "OUTER-CA-2"),))
    assert "does not exist yet" in simulate(NET, [cert], S).blocked["X-1"]
    trip = Order("X-2", date(2027, 1, 20), "RIDGE", (Step("crl", "RIDGE-OUT"),))
    assert "21 days" in simulate(NET, [trip], S).blocked["X-2"]


def test_a_certificate_that_would_cut_off_a_remote_site_blocks_the_next_job_there():
    ca = Order("A", date(2027, 1, 18), "HUB", (Step("ca", "outer"),))
    cut = Order("B", date(2027, 1, 19), "CEDAR", (Step("cert", "CEDAR-OUT", "OUTER-CA-2"),))
    mend = Order("C", date(2027, 1, 20), "CEDAR", (Step("cert", "CEDAR-OUT", "OUTER-CA-1"),))
    got = simulate(NET, [ca, cut, mend], S)
    assert got.dark["CEDAR"][0]["from"] == date(2027, 1, 19) and "only way in" in got.blocked["C"]
