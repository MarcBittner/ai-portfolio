from fastapi.testclient import TestClient

from waves.api import app
from waves.engine import SITES, plan

c = TestClient(app)


def upgraded(p):
    return [s for w in p["waves"] for s in w["sites"]]


def test_plan_places_every_site_exactly_once():
    p = c.post("/api/plan", json={}).json()
    ids = [s["id"] for s in upgraded(p)] + [s["id"] for s in p["blocked"]]
    assert sorted(ids) == sorted(s["id"] for s in SITES)
    assert p["waves"][0]["canary"] and len(p["waves"][0]["sites"]) == 3


def test_old_database_never_upgrades_and_blackouts_are_respected():
    p = plan(per_night=12)
    assert all(s["pg"] >= 15 for s in upgraded(p))
    assert p["blocked"] and all(s["pg"] < 15 for s in p["blocked"])
    by_id = {s["id"]: s for s in SITES}
    for w in p["waves"]:
        for s in w["sites"]:
            b = by_id[s["id"]]["blackout"]
            assert not b or not b[0] <= w["date"] <= b[1]


def test_following_the_sun_costs_fewer_out_of_hours_minutes():
    p = plan()
    assert p["totals"]["out_of_hours_min"] < p["totals"]["home_team_only_min"]


def test_bad_canary_holds_every_later_wave():
    r = c.post("/api/gate", json={"wave": 1, "error_pct": 4.0, "p95_ms": 900, "cron_backlog_min": 3}).json()
    assert r["decision"] == "hold" and r["held_waves"] == len(plan()["waves"]) - 1 and r["rollback"]
    ok = c.post("/api/gate", json={"wave": 1, "error_pct": 0.2, "p95_ms": 900, "cron_backlog_min": 3}).json()
    assert ok["decision"] == "go" and not ok["held_waves"]


def test_wrong_input_names_the_field():
    r = c.post("/api/plan", json={"per_night": 0})
    assert r.status_code == 422 and "per_night" in r.text
    assert c.post("/api/gate", json={"wave": 99, "error_pct": 0, "p95_ms": 0, "cron_backlog_min": 0}).status_code == 404


def test_exports_list_the_sites_of_the_wave():
    p = plan()
    for kind in ("actions", "argocd"):
        text = c.get(f"/api/export/{kind}?wave=1").text
        assert all(s["id"] in text for s in p["waves"][0]["sites"])

def test_export_follows_the_chosen_settings():
    p = plan(per_night=2)
    text = c.get("/api/export/argocd?per_night=2&wave=2").text
    assert [ln.split()[-1] for ln in text.splitlines() if "- site:" in ln] == [s["id"] for s in p["waves"][1]["sites"]]
