from fastapi.testclient import TestClient

from postplan import core
from postplan.api import app

client = TestClient(app)
NOW, NEW = core.as_posts(core.CURRENT), core.as_posts(core.NEW_SITE)


def test_one_post_round_the_clock_needs_relief():
    lobby = core.plan(NOW[:1], {})["posts"][0]
    # 8760 post hours over 2080 - 136 - 48 - 40 = 1856 worked hours
    assert lobby["annual_hours"] == 8760
    assert lobby["fte"] == 4.72


def test_new_building_adds_cost_people_and_a_shortfall():
    body = client.post("/api/plan", json={"posts": NOW}).json()
    more = client.post("/api/plan", json={"posts": NOW + NEW}).json()
    assert body["over"] < 0 and body["hire"] < 2
    assert more["cost"] > body["cost"] and more["over"] > 0 and more["hire"] > body["hire"] + 8
    assert f"Short by {core.money(more['over'])}." in more["request"]


def test_overtime_is_refused_when_it_would_wear_people_out():
    roles = {r["role"]: r for r in core.plan(NOW + NEW, {})["roles"]}
    assert not roles["officer"]["overtime_possible"] and not roles["lead"]["overtime_possible"]
    assert {r["role"]: r for r in core.plan(NOW, {})["roles"]}["officer"]["overtime_possible"]


def test_contract_post_is_priced_at_the_bill_rate_and_needs_no_hires():
    dock = {**NOW[4], "by": "contract"}
    out = core.plan([dock], {"have_officer": 0})
    assert out["cost"] == round(core.post_hours(dock) * core.SETTINGS["contract_rate"])
    assert out["hire"] == 0


def test_values_out_of_range_are_refused():
    assert client.post("/api/plan", json={"posts": [{**NOW[0], "hours": 25}]}).status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "guided tour" in client.get("/").text
