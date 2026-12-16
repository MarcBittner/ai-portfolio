import re

import pytest

from t3review import clock, evaluate, metrics, seed

TEAM_IDS = [t["id"] for t in seed.TEAMS]
EXPECTED_SLOW = {"telematics-ingest": "ci", "fleet-service": None, "rental-marketplace": "release_wait", "driver-safety": "review_wait"}


def test_health(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["teams"] == 4 and r["prs"] > 100


def test_org_view_four_teams_and_commitments(client):
    org = client.get("/api/org").json()
    assert [t["id"] for t in org["teams"]] == TEAM_IDS
    assert (org["on_track"], org["total"]) == (3, 5)
    for t in org["teams"]:
        m = t["metrics"]
        assert m["prs"] in range(25, 41) and m["cycle_time_hours"] > 0 and m["prs_per_week"] > 0 and m["deploys_per_week"] >= 2
        assert t["commitments"]


@pytest.mark.parametrize("tid", TEAM_IDS)
def test_drill_changes_the_bottleneck_per_team(client, tid):
    v = client.get(f"/api/teams/{tid}").json()
    assert v["metrics"]["bottleneck"] == EXPECTED_SLOW[tid]
    assert len(v["open_prs"]) == 8
    ages = [p["age_hours"] for p in v["open_prs"]]
    assert ages == sorted(ages, reverse=True)
    assert len(v["rota_options"]) == 3 and "median_lost_hours" in v["handoff"]
    assert set(v["metrics"]["stages"]) == {"coding", "review_wait", "ci", "release_wait"}


def test_bottlenecks_differ_across_teams(client):
    slow = {client.get(f"/api/teams/{t}").json()["metrics"]["bottleneck"] for t in TEAM_IDS}
    assert slow == {"ci", "release_wait", "review_wait", None}


def test_driver_safety_loses_hours_to_the_time_zone_gap():
    drv = seed.BY_ID["driver-safety"]
    ho = metrics.handoff(drv, seed.HISTORY["driver-safety"])
    assert ho["median_lost_hours"] >= 2 and ho["share_of_review_wait"] > 0.2
    other = metrics.handoff(seed.BY_ID["telematics-ingest"], seed.HISTORY["telematics-ingest"])
    assert other["median_lost_hours"] < ho["median_lost_hours"]
    opts = {o["zone"]: o for o in metrics.team_view("driver-safety")["rota_options"]}
    assert opts["UK"]["cycle_change_pct"] < 0
    assert metrics.team_view("driver-safety")["recommended_rota"]["zone"] == "UK"


def test_proposed_targets_are_code_checked_arithmetic(client):
    for tid in ("telematics-ingest", "rental-marketplace", "driver-safety"):
        v = client.get(f"/api/teams/{tid}").json()
        m, t = v["metrics"], v["proposal"]["proposal"]["targets"]
        assert len(t) == 2
        for k, val in t.items():
            assert (val <= m[k] * 0.8 + 1e-9) if k == "cycle_time_hours" else (val >= m[k] * 1.2 - 1e-9)
        assert all(c["ok"] for c in v["proposal"]["result"]["checks"])


def test_fleet_abstains_with_a_reason(client):
    v = client.get("/api/teams/fleet-service").json()
    assert v["proposal"] is None and "1:1s" in v["abstain"]
    assert client.post("/api/teams/fleet-service/adopt", json={}).status_code == 404


def test_bad_proposals_rejected_with_reason(client):
    bads = client.get("/api/teams/telematics-ingest").json()["bad_proposals"]
    assert len(bads) == 6
    for b in bads:
        r = client.post("/api/teams/telematics-ingest/check", json={"bad_id": b["id"]}).json()
        assert r["accepted"] is False and r["reason"], b["id"]
    own = client.post("/api/teams/telematics-ingest/check", json={"proposal": {"bottleneck": "ci", "targets": {"lines_of_code": 9000, "prs_per_week": 7.0}}}).json()
    assert own["accepted"] is False


def test_good_proposal_accepted_via_check(client):
    v = client.get("/api/teams/telematics-ingest").json()
    r = client.post("/api/teams/telematics-ingest/check", json={"proposal": v["proposal"]["proposal"]}).json()
    assert r["accepted"] is True and r["checks"]


def test_adopt_changes_state_and_flows_to_export(client):
    before = client.get("/export").text
    assert "(proposed)" in before and "(adopted)" not in before
    r = client.post("/api/teams/driver-safety/adopt", json={"rota": "UK"}).json()
    assert r["decision"] == "adopted" and r["simulated"] and r["rota"] == "UK"
    assert client.post("/api/teams/driver-safety/adopt", json={"rota": "UK"}).status_code == 409
    assert client.get("/api/audit").json()[-1]["team"] == "driver-safety"
    assert client.get("/api/teams/driver-safety").json()["adopted"]["rota"] == "UK"
    assert next(t for t in client.get("/api/org").json()["teams"] if t["id"] == "driver-safety")["adopted"] is True
    after = client.get("/export").text
    assert "(adopted)" in after and "UK working hours" in after


def test_adopt_rejects_unknown_rota(client):
    assert client.post("/api/teams/driver-safety/adopt", json={"rota": "MARS"}).status_code == 422
    assert client.get("/api/audit").json() == []


def test_sessions_are_isolated_and_reset(client):
    from fastapi.testclient import TestClient

    from t3review.api import app

    client.post("/api/teams/telematics-ingest/adopt", json={})
    assert len(client.get("/api/audit").json()) == 1
    with TestClient(app) as other:
        assert other.get("/api/audit").json() == []
    client.post("/api/reset")
    assert client.get("/api/audit").json() == []
    assert client.post("/api/teams/telematics-ingest/adopt", json={}).status_code == 200


def test_export_is_one_printable_page(client):
    data = client.get("/api/export").json()
    assert data["on_track"] == 3 and len(data["teams"]) == 4 and len(data["commitments"]) == 5
    html = client.get("/export").text
    assert "@page" in html and "window.print()" in html and "No real EquipmentShare data" in html
    assert html.count("<table") == 2 and "3 of 5 commitments on track" in html
    for t in seed.TEAMS:
        assert t["name"] in html
    assert "second reviewer rota" in html.lower()


def test_unknown_team_404(client):
    assert client.get("/api/teams/nope").status_code == 404
    assert client.post("/api/teams/nope/check", json={"bad_id": "x"}).status_code == 404


def test_eval_gate_has_ten_cases_and_passes(client):
    e = client.get("/api/eval").json()
    assert e["gate"] and e["total"] == 10 and evaluate.run()["gate"]


def test_page_references_only_existing_elements(client):
    html = client.get("/").text
    assert 'id="app"' in html
    static = set(re.findall(r'id="([\w-]+)"', html.split("<script>")[0]))
    script = html.split("<script>")[1]
    needed_at_load = set(re.findall(r'\$\("([\w-]+)"\)', script.split("async function home")[0]))
    assert needed_at_load <= static
    dynamic = set(re.findall(r'id="([\w-]+)"', script))
    used = set(re.findall(r'\$\("([\w-]+)"\)', script))
    assert used <= static | dynamic


def test_seed_is_deterministic():
    again = seed._history(seed.TEAMS[0])
    assert [p["id"] for p in again] == [p["id"] for p in seed.HISTORY["telematics-ingest"]]
    assert metrics.measure(again) == metrics.measure(seed.HISTORY["telematics-ingest"])


def test_working_hours_arithmetic():
    friday_evening = 4 * 24 + 19
    assert clock.next_open(friday_evening, "UK") == 7 * 24 + 9
    assert clock.add_working(friday_evening, 2, "UK") == 7 * 24 + 11
    assert clock.in_hours(10, "UK") and not clock.in_hours(10, "PT")
    assert clock.next_window(0, seed.RELEASE_TRAIN) == 16
    assert clock.next_window(17, seed.RELEASE_TRAIN) == 2 * 24 + 16


def test_empty_history_fails_the_checks():
    m = metrics.measure([{**p, "week": 0} for p in seed.HISTORY["telematics-ingest"][:5]])
    assert m["bottleneck"] is None and metrics.deterministic(m) is None


def test_handoff_cross_zone_median_explains_zero_overall_median():
    from pathlib import Path
    ho = metrics.handoff(seed.BY_ID["telematics-ingest"], seed.HISTORY["telematics-ingest"])
    assert ho["median_lost_hours"] == 0 and ho["lost_per_week"] > 0
    assert ho["median_lost_cross_hours"] > 0
    html = (Path(metrics.__file__).parent / "static" / "index.html").read_text()
    assert "median ${h.median_lost_hours}h per pull request" not in html
    assert "median_lost_cross_hours" in html


def test_weekly_loss_figure_shows_its_own_arithmetic():
    from pathlib import Path
    prs = seed.HISTORY["telematics-ingest"]
    ho = metrics.handoff(seed.BY_ID["telematics-ingest"], prs)
    assert ho["lost_per_week"] == round(ho["total_lost_hours"] / ho["weeks"], 1)
    assert ho["cross_prs"] == round(ho["cross_zone_pct"] * len(prs) / 100)
    assert ho["max_lost_hours"] >= ho["median_lost_cross_hours"]
    html = (Path(metrics.__file__).parent / "static" / "index.html").read_text()
    for field in ("h.total_lost_hours", "h.weeks", "h.cross_prs", "h.max_lost_hours"):
        assert field in html
