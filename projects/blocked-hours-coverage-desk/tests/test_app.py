import pytest
from fastapi.testclient import TestClient

from coverdesk.main import app

client = TestClient(app)


def review(plan=None, **more):
    r = client.post("/api/review", json={"plan": plan or {}} | more)
    assert r.status_code == 200, r.text
    return r.json()


def site(result, name):
    return next(s for s in result["sites"] if s["site"] == name)


FOUND = {"starts": {"Boston specialist": "07:00"}, "approval": "donor", "after": "vendor"}


def test_the_reply_target_is_met_while_london_loses_most():
    out = review()
    assert out["replyMet"] == 1 and out["code"] == "gap" and out["lost"] == 244.3
    assert site(out, "London")["lost"] > site(out, "Boston")["lost"] > site(out, "Portland")["lost"]
    assert out["tickets"][0]["what"] == "Shared drive offline"
    # 08:40 to 09:00 is evening-or-morning work, 09:00 to 13:45 the working day: 5 h 05 min for 11 people.
    assert out["tickets"][0]["lost"] == 55.9


def test_following_the_steps_brings_each_site_inside_the_limit_and_the_budget():
    out = review()
    assert out["steps"][0]["text"].startswith("Boston specialist starts at 07:00")
    out = review(FOUND)
    assert (out["code"], out["cost"], out["over"]) == ("ok", 23_000, [])
    assert out["lost"] < out["today"] * 0.4
    # The desk then gives back 8.08 hours in 4 weeks for 31,000 a year: 31,000 / (8.08 / 4 * 52) = 295 an hour.
    desk = next(s for s in out["steps"] if s["kind"] == "desk")
    assert (desk["saved"], desk["perHour"]) == (8.1, 295)


def test_a_rota_of_three_breaks_a_rule_and_the_hire_repairs_it():
    assert review({"after": "team"})["code"] == "rules"
    out = review({"after": "team", "hire": True, "budget": 200_000})
    assert out["breaks"] == [] and sum(out["pages"].values()) > 0


def test_holding_the_donor_line_has_a_price_and_dropping_it_is_named():
    out = review(FOUND | {"desk": True})
    assert out["rules"]["donorTickets"] == 3 and out["rules"]["donorHours"] > 0
    let = review(FOUND | {"desk": True, "vendor_donor": True})
    assert let["code"] == "rules" and "donor records, 3 times" in let["breaks"][0]
    assert "I advise against it" in let["case"][3]["text"]


def test_a_rule_that_is_broken_already_is_not_blamed_on_the_next_step():
    out = review(FOUND | {"vendor_donor": True})
    assert out["breaks"]
    later = [s for s in out["steps"] if s["kind"] == "start"]
    assert later and not any(s["breaks"] for s in later)


def test_a_step_says_on_how_many_tickets_most_of_its_gain_rests():
    # The night line gives back 55.2 hours. Four outages give 22 + 13 + 9.3 + 9 = 53.3 of them, three only 44.3 (80%).
    out = review({"starts": {"Boston specialist": "07:00"}, "approval": "donor"})
    line = next(s for s in out["steps"] if s["change"].get("after") == "vendor")
    assert line["saved"] == 55.2 and line["mostFrom"] == 3
    assert "blocks 5 people or more" in review(FOUND)["case"][1]["text"]


def test_a_log_of_one_day_still_shows_who_is_at_work():
    tables = client.get("/api/sample").json()
    mine = tables | {"tickets": "\n".join(tables["tickets"].split("\n")[:3])}
    assert len(review(tables=mine)["strip"]) == 1


def test_an_unknown_address_leads_back_to_the_page():
    r = client.get("/nowhere", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (307, "/")
    assert client.get("/api/nowhere").status_code == 404


def test_the_case_uses_the_numbers_of_the_plan():
    out = review(FOUND)
    text = " ".join(c["text"] for c in out["case"])
    for part in ("23,000 a year", f"{round(out['today'])} hours", f"{round(out['lost'])} hours", "Boston specialist"):
        assert part in text


def test_two_visitors_do_not_see_each_others_tables():
    tables = client.get("/api/sample").json()
    mine = tables | {"tickets": "\n".join(tables["tickets"].split("\n")[:3])}
    assert len(review(tables=mine)["tickets"]) == 2
    assert len(review()["tickets"]) > 100


@pytest.mark.parametrize(
    ("table", "old", "new", "says"),
    [
        ("sites", "Europe/London", "London", "time zone"),
        ("sites", "09:00,18:00", "18:00,09:00", "later than"),
        ("team", "09:00,17:00", "9am,17:00", "09:00"),
        ("team", "device/access/app", "printers", "skills"),
        ("team", "Boston senior", "London specialist", "used by an option"),
        ("team", "09:00,17:00", "06:00,18:00", "at most 11 hours"),
        ("tickets", "2026-03-02", "02/03/2026", "2026-03-03 10:00"),
        ("tickets", "2026-03-02", "2024-03-02", "at most 62 days"),
        ("tickets", ",blocked,1,", ",blocked,-1,", "whole number"),
        ("tickets", "id,opened", "nr,opened", "Missing: id"),
        ("costs", "Own on-call rota", "Pizza", "one of"),
        ("costs", "31000", '"31000', "CSV"),
    ],
)
def test_a_wrong_table_is_named(table, old, new, says):
    tables = client.get("/api/sample").json()
    assert old in tables[table]
    tables[table] = tables[table].replace(old, new, 1)
    r = client.post("/api/review", json={"tables": tables})
    assert r.status_code == 422 and r.json()["table"] == table and says in r.json()["message"], r.json()


def test_bad_requests_stay_readable():
    assert client.post("/api/review", content=b"x" * 400_000).status_code == 413
    for plan in ({"starts": {"Boston senior": "03:00"}}, {"starts": {"Nobody": "08:00"}}, {"after": "robots"},
                 {"goal": -1}):
        r = client.post("/api/review", json={"plan": plan})
        assert r.status_code == 422 and r.json()["message"]
    assert client.post("/api/review", json={"tables": {"team": ""}}).json()["message"]
