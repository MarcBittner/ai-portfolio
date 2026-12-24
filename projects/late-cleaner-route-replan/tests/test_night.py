"""The night on a real PostgreSQL: a stale plan, a customer's change, a phone without signal."""
import json
import threading
import uuid

import pytest
from django.db import connection

from nightdesk import nights, sample
from nightdesk.models import Night


class Desk:
    def __init__(self, client):
        self.client = client
        self.s = client.post("/api/nights", {}, content_type="application/json").json()

    def do(self, what, ok=200, **body):
        r = self.client.post(f"/api/nights/{self.s['id']}/{what}", body, content_type="application/json")
        assert r.status_code == ok, r.content
        if ok == 200:
            self.s = r.json()
        return r.json()

    def option(self, key):
        return next(o for o in self.s["plan"]["options"] if o["key"] == key)

    def send(self, key="return", ok=200):
        return self.do("dispatch", ok, plan=self.s["plan"]["number"], option=key)

    def order(self, code):
        return next(o for o in self.s["orders"] if o["code"] == code)

    def step(self, van, order=""):
        return next(s for s in self.s["steps"] if s["van"] == van and s["order"] == order)

    def scan(self, *steps, ids=None, loaded=None):
        ids = ids or [str(uuid.uuid4()) for _ in steps]
        return self.do("scans", van=steps[0]["van"], scans=[
            {"id": i, "position": s["position"], "at": s["at"], "order": s["order"]} | ({"orders": loaded} if loaded and s["kind"] == "load" else {})
            for i, s in zip(ids, steps, strict=True)])["results"]


@pytest.fixture
def desk(db, client):
    return Desk(client)


def test_the_three_options_of_the_sample_night(desk):
    kept = {o["key"]: (o["kept"], o["partial"], o["moved"]) for o in desk.s["plan"]["options"]}
    assert kept == {"go": (8, ["103", "203"], ["105", "205"]), "hold": (10, [], ["102", "201"]), "return": (12, [], [])}
    assert desk.s["plan"]["best"] == "return"


def test_every_stop_is_inside_its_window_and_late_bags_ride_after_the_return(desk):
    for o in desk.s["plan"]["options"]:
        for steps in o["vans"].values():
            loads = 0
            for s in steps:
                loads += s["kind"] == "load"
                if s["kind"] == "stop":
                    order = desk.order(s["order"])
                    assert order["from"] <= s["clock"] <= order["to"]
                    if order["late"] and o["key"] == "return" and not s["part"]:
                        assert loads == 2


def test_a_later_cleaner_changes_the_advice(desk):
    desk.do("partner", partner="Northside Cleaners", ready="20:00")
    desk.do("options")
    assert (desk.option("return")["kept"], desk.option("return")["partial"]) == (10, ["103", "203"])
    desk.do("partner", partner="Northside Cleaners", ready="17:00")
    desk.do("options")
    assert [(o["key"], o["kept"]) for o in desk.s["plan"]["options"]] == [("go", 12)]


def test_routes_made_before_a_customers_change_are_refused_and_nothing_is_written(desk):
    desk.do("customer", order="205", wish="tomorrow")
    r = desk.send(ok=409)
    assert r["changed"] == ["Order 205, Grace Lin: the customer changed it to tomorrow"]
    fresh = desk.client.get(f"/api/nights/{desk.s['id']}").json()
    assert fresh["steps"] == [] and fresh["applied"] == ""
    desk.do("options")
    assert desk.option("return")["of"] == 11
    desk.send()
    assert "205" not in {s["order"] for s in desk.s["steps"]}


def test_a_new_time_from_the_cleaner_also_makes_the_routes_old(desk):
    desk.do("partner", partner="Northside Cleaners", ready="19:10")
    assert desk.send(ok=409)["changed"] == ["Northside Cleaners: bags now reach the hub at 19:10"]


def test_options_replaced_by_newer_ones_cannot_be_sent(desk):
    old = desk.s["plan"]["number"]
    desk.do("options")
    desk.do("dispatch", 409, plan=old, option="return")


def test_orders_moved_by_dispatch_say_so_and_come_back_with_a_new_plan(desk):
    desk.send("go")
    assert (desk.order("205")["evening"], desk.order("205")["moved_by"]) == ("tomorrow", "dispatch")
    desk.do("options")
    desk.send("return")
    assert (desk.order("205")["evening"], desk.order("205")["moved_by"]) == ("tonight", "")


def test_a_delivery_made_without_signal_beats_the_customers_later_wish(desk):
    desk.send()
    load, stop = desk.step("Van 2"), desk.step("Van 2", "201")
    desk.do("customer", order="201", wish="tomorrow")  # the phone in the van does not know this
    assert desk.order("201")["evening"] == "tomorrow"
    results = desk.scan(stop, load, loaded=["201", "202"])  # sent in the wrong order on purpose
    assert [r["result"] for r in results] == ["ok", "conflict"]
    assert (desk.order("201")["evening"], desk.order("201")["delivered_at"]) == ("tonight", stop["clock"])


def test_a_phone_with_signal_leaves_a_postponed_order_at_the_hub(desk):
    desk.send()
    desk.do("customer", order="201", wish="tomorrow")
    desk.scan(desk.step("Van 2"), loaded=["202"])
    assert desk.order("201")["bags"][0]["place"] == "partner"
    assert desk.scan(desk.step("Van 2", "201"))[0]["result"] == "refused"


def test_the_phone_sends_what_it_did_in_order(desk):
    desk.send()
    load, stop = desk.step("Van 2"), desk.step("Van 2", "201")
    desk.scan(load)
    desk.do("customer", order="201", wish="tomorrow")
    results = desk.scan(stop)
    assert results[0]["result"] == "conflict" and "Tomorrow's visit is cancelled" in results[0]["text"]
    o = desk.order("201")
    assert (o["evening"], o["moved_by"], o["delivered_at"]) == ("tonight", "", stop["clock"])
    desk.do("customer", 409, order="201", wish="tomorrow")


def test_a_batch_sent_twice_counts_once(desk):
    desk.send()
    steps = [desk.step("Van 2"), desk.step("Van 2", "201")]
    ids = [str(uuid.uuid4()), str(uuid.uuid4())]
    assert [r["result"] for r in desk.scan(*steps, ids=ids)] == ["ok", "ok"]
    log = len(desk.s["log"])
    assert [r["result"] for r in desk.scan(*steps, ids=ids)] == ["repeat", "repeat"]
    assert [r["result"] for r in desk.scan(*steps)] == ["repeat", "repeat"]  # tapped again: new ids, same steps
    assert len(desk.s["log"]) == log


def test_a_stop_before_loading_is_refused_and_can_be_sent_again(desk):
    desk.send()
    late = desk.step("Van 2", "205")
    ids = [str(uuid.uuid4())]
    assert desk.scan(late, ids=ids)[0]["result"] == "refused"
    for s in [s for s in desk.s["steps"] if s["van"] == "Van 2" and s["kind"] == "load"]:
        desk.scan(s)
    assert desk.scan(late, ids=ids)[0]["result"] == "ok"


def test_part_of_an_order_leaves_the_rest_for_tomorrow(desk):
    desk.send("go")
    van = next(s["van"] for s in desk.s["steps"] if s["order"] == "203")
    results = desk.scan(desk.step(van), desk.step(van, "203"))
    assert "1 bag follows tomorrow" in results[1]["text"]
    assert {b["what"]: b["place"] for b in desk.order("203")["bags"]} == {"Bedding": "customer", "Evening dress": "partner"}


def test_no_new_routes_once_a_van_has_loaded(desk):
    desk.send()
    desk.scan(desk.step("Van 1"))
    for what, body in (("options", {}), ("dispatch", {"plan": 1, "option": "go"}),
                       ("partner", {"partner": "Northside Cleaners", "ready": "20:00"})):
        assert "already loaded" in desk.do(what, 409, **body)["detail"]


def test_two_visitors_do_not_meet(desk, client):
    other = Desk(client)
    other.do("customer", order="101", wish="tomorrow")
    assert client.get(f"/api/nights/{desk.s['id']}").json()["orders"][0]["evening"] == "tonight"


OWN = sample.HEADER + "\n1,Ann,40.01,-100,18:00,19:00,Van A,no,Coat@Quick Clean\n"


def test_own_orders(desk):
    desk.do("orders", csv=OWN)
    assert [o["customer"] for o in desk.s["orders"]] == ["Ann"] and desk.s["plan"]["options"][0]["kept"] == 1
    desk.do("partner", partner="Quick Clean", ready="18:20")
    assert desk.s["log"][0]["who"] == "Quick Clean"
    desk.do("options")
    assert desk.s["plan"]["best"] == "hold" or desk.option("return")["kept"] == 1


@pytest.mark.parametrize("csv, says", [
    ("a,b\n1,2", "first line must be"),
    (sample.HEADER, "first line must be"),
    (OWN.replace("40.01", "north"), "Line 2: lat and lon"),
    (OWN.replace("40.01", "nan"), "Line 2: lat or lon"),
    (OWN.replace("18:00", "25:00"), "Line 2: \"25:00\" is not"),
    (OWN.replace("19:00", "17:00"), "window ends before"),
    (OWN.replace("Coat@Quick Clean", "Coat"), "what@partner"),
    (OWN + OWN.splitlines()[1], "there twice"),
    (OWN + "\n".join(OWN.splitlines()[1].replace("1,", f"{i},", 1) for i in range(2, 30)), "holds up to 24"),
])
def test_bad_orders_name_the_line_and_keep_the_night(desk, csv, says):
    assert says in desk.do("orders", 422, csv=csv)["detail"]
    assert len(desk.client.get(f"/api/nights/{desk.s['id']}").json()["orders"]) == 12


@pytest.mark.parametrize("what, body, status", [
    ("partner", {"partner": "Northside Cleaners", "ready": "late"}, 422), ("partner", {"partner": "X", "ready": "18:00"}, 404),
    ("customer", {"order": "999", "wish": "tomorrow"}, 404), ("customer", {"order": "101", "wish": "fly"}, 422),
    ("dispatch", {"plan": True, "option": "go"}, 422), ("scans", {"van": "Van 1", "scans": []}, 422),
    ("scans", {"van": "Van 1", "scans": [{"id": "x", "position": 0, "at": 1}]}, 422), ("nothing", {}, 404)])
def test_wrong_input_gets_a_readable_answer(desk, what, body, status):
    assert desk.do(what, status, **body)["detail"]


def test_unknown_night_and_health(db, client):
    assert client.get(f"/api/nights/{uuid.uuid4()}").status_code == 404
    assert client.get("/health").json() == {"status": "ok", "database": "postgresql"}


def test_24_orders_all_late_are_answered_in_time(desk):
    rows = [f"{i},C{i},{40 + (i % 5) / 100},{-100 + (i % 7) / 100},18:00,21:30,Van {i % 3},yes,A@Late Co; B@Fine Co"
            for i in range(24)]
    desk.do("orders", csv="\n".join([sample.HEADER, *rows]))
    desk.do("partner", partner="Late Co", ready="18:30")
    desk.do("options")
    assert desk.option("hold")["kept"] > 12


@pytest.mark.django_db(transaction=True)
def test_dispatch_and_customer_at_the_same_moment():
    """Whoever is second sees what the first one did: no route may hold an order the customer had already moved."""
    outcomes = set()
    for _ in range(12):
        night = nights.create()
        gate, errors = threading.Barrier(2), []

        def run(fn, gate=gate, errors=errors):
            try:
                gate.wait()
                fn()
            except nights.Refused as e:
                errors.append(e.status)
            finally:
                connection.close()

        both = [threading.Thread(target=run, args=(f,)) for f in (
            lambda n=night: nights.dispatch(n.id, 1, "return"), lambda n=night: nights.customer(n.id, "205", "tomorrow"))]
        [t.start() for t in both]
        [t.join() for t in both]
        s = nights.state(Night.objects.get(id=night.id))
        step = next((x for x in s["steps"] if x["order"] == "205"), None)
        if errors:
            assert errors == [409] and s["steps"] == []
        else:
            assert step["state"] == "skipped"
        outcomes.add(bool(errors))
    assert outcomes


def test_own_hub(desk):
    far = OWN.replace("40.01,-100", "52.51,13.41")
    desk.do("orders", csv=far)
    assert desk.s["plan"]["options"][0]["moved"] == ["1"]  # the sample hub is an ocean away
    desk.do("orders", csv=far, hub="52.52, 13.40")
    assert desk.s["plan"]["options"][0]["kept"] == 1
    assert "hub" in desk.do("orders", 422, csv=far, hub="somewhere")["detail"]


def test_the_advice_does_not_drop_an_on_time_customer_for_more_late_orders(desk):
    # Ann lives 36 minutes out and is due by 18:10. Waiting until 18:25 saves Lee and Mo but loses her.
    desk.do("orders", csv=sample.HEADER + """
A,Ann,40.1,-100,18:00,18:10,V,no,X@Fine
L,Lee,39.985,-100,18:00,18:45,V,no,Y@Late
M,Mo,39.983,-100,18:00,18:45,V,no,Y@Late""")
    desk.do("partner", partner="Late", ready="18:20")
    desk.do("options")
    assert (desk.option("hold")["kept"], desk.option("hold")["moved"]) == (2, ["A"])
    assert desk.s["plan"]["best"] == "go"


def test_new_routes_of_the_same_kind_can_be_sent_after_the_first_ones(desk):
    desk.send()
    assert [o["key"] for o in desk.s["plan"]["options"] if o["sent"]] == ["return"]
    desk.do("partner", partner="Northside Cleaners", ready="19:10")
    desk.do("options")
    assert not any(o["sent"] for o in desk.s["plan"]["options"])
    desk.send()
    assert desk.option("return")["sent"]
    assert min(s["clock"] for s in desk.s["steps"] if s["kind"] == "load" and s["position"]) == "19:15"


def test_scans_of_a_replaced_route_count_for_the_customer_who_got_the_bags(desk):
    desk.send()
    old = [desk.step("Van 2"), desk.step("Van 2", "201")]
    desk.do("customer", order="201", wish="tomorrow")
    desk.do("partner", partner="Northside Cleaners", ready="20:30")
    desk.do("options")
    desk.send("go")  # the phone in the van has no signal and still shows the old route
    assert desk.step("Van 2", "202")["position"] == 1
    results = desk.scan(*old, loaded=["201"])
    assert [r["result"] for r in results] == ["conflict", "conflict"]
    assert "load 202, 204, 206 at the hub too" in results[0]["text"]
    assert desk.order("201")["delivered_at"] == "18:00" and desk.order("202")["delivered_at"] is None
    assert "already loaded" in desk.do("options", 409)["detail"]
    # The bags of the new route are still at the hub, so its load stays open.
    assert desk.step("Van 2")["state"] == "open"
    assert desk.scan(desk.step("Van 2"), desk.step("Van 2", "202"), loaded=["202", "204", "206"])[1]["result"] == "ok"
    assert desk.scan(old[1])[0]["result"] == "repeat"


def test_a_scan_before_any_route_was_sent_is_refused(desk):
    r = desk.do("scans", van="Van 1", scans=[{"id": str(uuid.uuid4()), "position": 0, "at": 1050, "orders": ["101"]}])
    assert r["results"][0]["result"] == "refused"


def test_part_first_also_takes_back_tomorrow(desk):
    desk.do("customer", order="205", wish="tomorrow")
    desk.do("customer", order="205", wish="part")
    assert (desk.order("205")["evening"], desk.order("205")["part_ok"]) == ("tonight", True)


def test_an_order_called_hub_keeps_its_own_place(desk):
    far = OWN.replace("1,Ann,40.01", "hub,Ann,52.01")
    desk.do("orders", csv=far)
    assert desk.s["plan"]["options"][0]["moved"] == ["hub"]


@pytest.mark.parametrize("what, raw", [
    ("orders", json.dumps({"csv": OWN.replace("Ann", "A\rnn")})), ("orders", json.dumps({"csv": OWN.replace("Ann", "\ud800")})),
    ("orders", json.dumps({"csv": OWN, "hub": 5})), ("customer", '{"order": "\\ud800", "wish": "tomorrow"}'), ("customer", "[" * 50_000),
    ("scans", json.dumps({"van": "Van 1", "scans": [{"id": str(uuid.uuid4()), "position": 0, "at": 1, "order": "\ud800"}]}))])
def test_broken_text_gets_a_readable_answer(desk, what, raw):
    r = desk.client.post(f"/api/nights/{desk.s['id']}/{what}", raw, content_type="application/json")
    assert r.status_code == 422 and r.json()["detail"]
