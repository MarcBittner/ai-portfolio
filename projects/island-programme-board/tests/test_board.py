from fastapi.testclient import TestClient

from board.api import app
from board.engine import COUNTRIES, TASKS, portfolio

c = TestClient(app)


def one(p, key):
    return next(x for x in p["countries"] if x["id"] == key)


def test_no_task_starts_before_what_it_depends_on():
    for country in portfolio({}, {})["countries"]:
        t = {x["id"]: x for x in country["tasks"]}
        for x in t.values():
            assert all(t[d]["end"] <= x["start"] for d in TASKS[x["id"]]["after"])


def test_late_agreement_moves_go_live_invoices_and_margin():
    base = one(portfolio({}, {}), "verrin")
    r = c.post("/api/portfolio", json={"slips": {"verrin": {"dsa": 8}}})
    late = one(r.json(), "verrin")
    assert late["go_live"] > base["go_live"] and late["weeks_late"] > 0
    assert late["margin"] < base["margin"] and late["moved_invoices"]
    assert one(r.json(), "calder") == one(portfolio({}, {}), "calder")


def test_slip_off_the_critical_path_does_not_move_go_live():
    base = one(portfolio({}, {}), "verrin")
    spare = next(x for x in base["tasks"] if x["spare"] >= 1)
    late = one(portfolio({"verrin": {spare["id"]: 1}}, {}), "verrin")
    assert late["go_live"] == base["go_live"]


def test_recovery_option_wins_back_weeks_and_says_its_cost():
    p = portfolio({"verrin": {"dsa": 8}}, {})
    options = one(p, "verrin")["options"]
    assert options and all(o["weeks_won"] > 0 for o in options)
    taken = one(portfolio({"verrin": {"dsa": 8}}, {"verrin": [options[0]["id"]]}), "verrin")
    assert taken["weeks_late"] == one(p, "verrin")["weeks_late"] - options[0]["weeks_won"]


def test_new_country_comes_from_the_same_playbook():
    r = c.post("/api/portfolio", json={"new_country": {"start": "2027-06-07", "records_m": 2.0, "value": 3000000}}).json()
    assert len(r["countries"]) == len(COUNTRIES) + 1
    assert {x["id"] for x in r["countries"][-1]["tasks"]} == set(TASKS)


def test_wrong_input_names_the_field():
    for body, field in (({"slips": {"verrin": {"nope": 1}}}, "slips"), ({"slips": {"verrin": {"dsa": 99}}}, "slips"),
                        ({"actions": {"atlantis": []}}, "actions")):
        r = c.post("/api/portfolio", json=body)
        assert r.status_code == 422 and field in str(r.json()["detail"])


def test_note_states_the_delay_and_the_decision():
    r = c.post("/api/note", json={"slips": {"verrin": {"secrev": 6}}})
    assert r.status_code == 200 and "weeks late" in r.text and "Decision needed" in r.text
