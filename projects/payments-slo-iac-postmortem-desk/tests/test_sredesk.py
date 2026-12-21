import pytest
from fastapi.testclient import TestClient

from sredesk import iac, incident, slo
from sredesk.api import app

client = TestClient(app)


def test_quiet_month_fires_nothing_and_has_budget_left():
    for s in slo.report("quiet")["services"]:
        assert s["status"] == "healthy" and s["budget_remaining_pct"] > 50
        assert not any(a["firing"] for a in s["alerts"])


def test_bad_deploy_pages_on_fast_burn_for_the_hit_service_only():
    r = {s["service"]: s for s in slo.report("bad-deploy")["services"]}
    hit = r["card-authorization"]
    assert [a["severity"] for a in hit["alerts"] if a["firing"]] == ["page", "ticket"]
    assert not any(a["firing"] for a in r["expense-sync"]["alerts"])


def test_slow_burn_tickets_but_does_not_page():
    s = next(x for x in slo.report("connection-exhaustion")["services"] if x["service"] == "virtual-card-issuing")
    fired = {a["severity"]: a["firing"] for a in s["alerts"]}
    assert fired == {"page": False, "ticket": True}


def test_burn_needs_both_windows():
    series = [(1000, 0)] * 100 + [(1000, 500)] * 1 + [(1000, 0)] * 5
    a = {x["severity"]: x for x in slo.alerts(series, 99.9)}
    assert a["page"]["burn_long"] >= 14.4 and a["page"]["burn_short"] == 0 and not a["page"]["firing"]


def test_hcl_is_reproducible_and_dev_has_looser_goal():
    assert iac.render_hcl("prod") == iac.render_hcl("prod")
    assert iac.fingerprint("dev") != iac.fingerprint("prod")
    assert "goal         = 0.9995" in iac.render_hcl("prod") and "goal         = 0.9955" in iac.render_hcl("dev")


def test_plan_is_empty_when_in_sync_and_flags_loosened_alert_as_high_risk():
    assert iac.plan("prod", "none")["clean"]
    ch = iac.plan("prod", "console-edit")["changes"]
    assert [c["resource"] for c in ch] == ["card-authorization-burn-page"] and ch[0]["risk"] == "high"
    assert ch[0]["diff"]["threshold"] == [36.0, 14.4]


def test_orphan_policy_is_a_low_risk_destroy():
    ch = iac.plan("prod", "orphan-policy")["changes"]
    assert ch == [{"action": "destroy", "resource": "legacy-wallet-latency", "why": "exists in the project, not in code", "risk": "low"}]


def test_every_service_has_an_slo_and_both_alerts():
    assert iac.policy_check("prod") == []


@pytest.mark.parametrize("sc", list(incident.INCIDENTS))
def test_generated_postmortems_pass_their_own_blameless_check(sc):
    d = incident.draft(sc)
    assert d["blameless_check"]["clean"] and d["actions"] and d["impact"]["budget_consumed_pct_of_month"] > 0


def test_blameless_check_flags_fault_language_and_named_people():
    r = incident.blameless("Human error: Dana pushed the change and forgot to run the canary. It was careless.")
    assert not r["clean"] and len(r["findings"]) >= 4


def test_api_roundtrip():
    assert client.get("/health").status_code == 200
    assert client.get("/api/slo/nope").status_code == 404
    assert client.get("/api/incident/bad-deploy").json()["impact"]["elevated_error_hours"] == 1
    assert client.get("/api/iac/plan/prod/console-edit").json()["changes"][0]["risk"] == "high"
    assert client.post("/api/blameless", json={"text": "The pool limit was never revisited."}).json()["clean"] is True
