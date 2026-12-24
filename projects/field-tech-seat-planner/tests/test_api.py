import pytest
from fastapi.testclient import TestClient

from seatplanner.main import app

client = TestClient(app)


def ask(rules=None, **change):
    s = client.get("/api/sample").json()
    s["rules"].update(rules or {})
    return client.post("/api/plan", json={**s, **change})


def test_the_guided_path():
    first = ask().json()["advice"]
    assert (first["kind"], first["city"], first["reference"]) == ("move", "Nashville", "Tulsa")
    assert first["equal"] == ["Birmingham", "Huntsville"]
    assert first["title"] == "Move the Tulsa seat to Nashville"
    assert "number 2 of 20 by on-site tickets, but 252 of its 330 were help desk work" in first["reasons"][0]
    # The help desk loses hours: the move is refused and the refusal names the gap.
    full = ask({"desk_spare": 25}).json()["advice"]
    assert full["title"] == "Refill the seat in Tulsa" and full["blocked"]["city"] == "Nashville"
    assert "0.9 h too few" in full["blocked"]["why"]
    # Technicians keep more walk-ups: the move is possible again.
    again = ask({"desk_spare": 25, "walkups_to_desk": 30}).json()["advice"]
    assert again["kind"] == "move" and again["blocked"] is None
    shipped = ask(playbook={"Laptop swap": "ship"}).json()["advice"]
    assert shipped["saving"] > first["saving"]


def test_no_hub_is_booked_past_its_hours_and_every_office_has_an_answer():
    out = ask().json()
    for o in out["options"]:
        assert len(o["offices"]) == 20
        assert all(h["used"] <= h["cap"] + 1e-6 for h in o["hubs"])
        assert o["yearly"] == pytest.approx(sum(o["cost"].values()))


def test_stress_compares_the_near_equal_cities_case_by_case():
    out = client.post("/api/stress", json=client.get("/api/sample").json()).json()
    assert out["contenders"] == ["Nashville", "Birmingham", "Huntsville", "Tulsa", None]
    cases = {c["case"]: c["results"] for c in out["cases"]}
    assert cases["Partner charges 25% more"][0]["holds"]
    assert cases["Help desk has half the spare hours"][0]["fails"]
    assert cases["Partner arrives on target"][4]["holds"]
    assert out["score"] == [sum(r[i]["holds"] for r in cases.values()) for i in range(5)]


def test_the_third_step_finds_a_sturdier_city_than_the_cheapest():
    s = client.get("/api/sample").json()
    s["rules"].update(desk_spare=25, walkups_to_desk=30)
    out = client.post("/api/stress", json=s).json()
    held = dict(zip(out["contenders"], out["score"], strict=True))
    assert (held["Nashville"], held["Huntsville"], len(out["cases"])) == (2, 5, 7)
    cost = {o["city"]: o["yearly"] for o in client.post("/api/plan", json=s).json()["options"]}
    assert round(cost["Huntsville"] - cost["Nashville"]) == 108


def test_own_files_run_through_import_and_plan():
    offices = "office,people,lat,lon\nDenver,80,,\nMine 4,30,39.9,-105.2\n"
    team = "seat,home,hours\nA,denver,28\n"
    tickets = ("ticket_id,office,category,opened,priority,worked,minutes\n"
               "1,Mine 4,Printer hardware,2026-09-14,High,on site,60\n2,Nowhere,Printer hardware,2026-09-14,High,on site,60\n")
    got = client.post("/api/import", json={"offices_csv": offices, "team_csv": team, "tickets_csv": tickets}).json()
    assert got["tickets"] == 1 and got["rejected"][0]["line"] == 3
    out = client.post("/api/plan", json={"offices": got["offices"], "team": got["team"], "leaver": "A",
                                         "tickets_csv": tickets})
    assert out.status_code == 200 and out.json()["advice"]["kind"] == "close"


@pytest.mark.parametrize(("files", "text"), [
    ({"offices_csv": "office,people\nAtlantis,5\n"}, "Offices, line 2"),
    ({"offices_csv": "office,people\nDenver,many\n"}, "Offices, line 2: people"),
    ({"offices_csv": ""}, "Offices: this is empty"),
    ({"team_csv": "seat,home,hours\nA,Boise,28\n"}, "not in the office list"),
    ({"tickets_csv": "ticket_id\n1\n"}, "Tickets: no 'office' column"),
])
def test_bad_files_get_a_readable_answer(files, text):
    good = {"offices_csv": "office,people\nDenver,80\n", "team_csv": "seat,home,hours\nA,Denver,28\n",
            "tickets_csv": "ticket_id,office,category,opened,priority,worked,minutes\n"}
    r = client.post("/api/import", json={**good, **files})
    assert r.status_code == 422 and text in r.json()["detail"]


def test_bad_numbers_and_unknown_seats_are_refused():
    assert ask({"desk_spare": -1}).status_code == 422
    assert ask(leaver="nobody").status_code == 422
    r = client.post("/api/plan", content='{"offices":[{"office":"A","lat":NaN,"lon":0,"people":1}],"team":[]}',
                    headers={"content-type": "application/json"})
    assert r.status_code == 422 and "lat" in r.json()["detail"]
    assert client.post("/api/plan", content="x" * 4_000_001).status_code == 413


def test_an_empty_team_and_a_vacant_seat_still_get_an_answer():
    assert ask(team=[], leaver=None).json()["advice"]["kind"] in ("add", "none")
