from fastapi.testclient import TestClient

from schoolhours import slo
from schoolhours.api import app

client = TestClient(app)
LONDON = {"day": "Tuesday", "start_utc": "09:30", "duration": 30, "failed_percent": 40, "regions": ["london"]}


def one(**change):
    r = client.post("/api/replay", json={**LONDON, **change})
    assert r.status_code == 200
    return r.json()["regions"][0]


def test_lesson_time_outage_spends_the_school_budget_and_pages():
    d = client.post("/api/replay", json=LONDON).json()
    r = d["regions"][0]
    assert d["plain_budget_used"] == 27.8
    assert r["budget_used"] == 119.0
    assert (r["action"], r["page_after"]) == ("page", 3)


def test_same_outage_at_night_wakes_nobody():
    r = one(start_utc="21:30")
    assert (r["action"], r["school_minutes"], r["budget_used"]) == ("note", 0, 0.0)


def test_blocked_pages_getting_through_page_at_any_hour():
    assert one(start_utc="21:30", fail_open=True)["action"] == "page"


def test_outage_running_into_the_school_day_pages_when_lessons_start():
    r = one(start_utc="07:00", duration=120)
    assert (r["page_after"], r["school_minutes"]) == (61, 60)


def test_small_short_fault_is_a_ticket():
    assert one(duration=10, failed_percent=1)["action"] == "ticket"


def test_weekend_is_judged_in_local_time():
    assert slo.in_school(6 * slo.DAY + 23 * 60, slo.REGIONS["sydney"][1])
    assert not slo.in_school(6 * slo.DAY + 9 * 60, 0)


def test_bad_input_names_the_field():
    r = client.post("/api/replay", json={**LONDON, "start_utc": "25:00"})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][1] == "start_utc"
    assert client.post("/api/replay", json={**LONDON, "regions": []}).status_code == 422


def test_terraform_covers_the_ticked_regions_with_a_school_gate():
    tf = client.post("/api/replay", json={**LONDON, "regions": ["sydney", "newyork"]}).json()["terraform"]
    assert tf.count('resource "google_monitoring_alert_policy"') == 4
    assert "hour(vector(time() + 36000)) >= 8 < 16" in tf and "vector(time() - 18000)" in tf
    assert "london" not in tf
