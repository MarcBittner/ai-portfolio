import json

import pytest
from fastapi.testclient import TestClient

from idlife import api, apps, directory, lifecycle

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def fresh():
    api.reset_state()


def first(event):
    return next(p for p in api.state["people"].values() if lifecycle.classify(p) == event)


@pytest.mark.parametrize("event", lifecycle.EVENTS)
def test_running_a_plan_clears_the_gap_and_a_second_run_does_nothing(event):
    p = first(event)
    body = {"approver": api.APPROVERS[0]}
    assert client.post(f"/api/identities/{p.id}/run", json=body).json()["remaining"] == 0
    assert lifecycle.classify(p) is None
    assert client.post(f"/api/identities/{p.id}/run", json=body).json()["applied"] == 0


def test_leaver_is_disabled_and_signed_out_before_access_is_removed():
    p = first("leaver")
    actions = [s["action"] for s in lifecycle.plan(p)]
    assert actions[:2] == ["disable_account", "revoke_sessions"]
    lifecycle.apply(p, lifecycle.plan(p))
    assert not p.enabled and not p.groups and not p.assignments


def test_expired_contract_counts_as_leaver_even_if_hr_says_active():
    p = first("mover")
    p.end_date = directory.TODAY.replace(year=directory.TODAY.year - 1)
    assert lifecycle.classify(p) == "leaver"


def test_privileged_grant_needs_a_listed_approver():
    p = next(
        p for p in api.state["people"].values()
        if lifecycle.classify(p) in ("joiner", "mover") and lifecycle.needs_approval(lifecycle.plan(p))
    )
    for approver in (None, api.REQUESTER):
        assert client.post(f"/api/identities/{p.id}/run", json={"approver": approver}).status_code == 403
    assert lifecycle.plan(p)
    assert client.post(f"/api/identities/{p.id}/run", json={"approver": api.APPROVERS[1]}).status_code == 200


def test_mover_removals_come_before_grants():
    actions = [s["action"].split("_")[0] for s in lifecycle.plan(first("mover"))]
    assert actions == sorted(actions, key=("remove", "add").index)


def test_runbook_uses_one_cmdlet_per_step_and_escapes_quotes():
    p = first("leaver")
    p.name = "Sean O'Brien"
    steps = lifecycle.plan(p)
    text = lifecycle.powershell(p, steps)
    assert "o''brien" in text
    assert text.count("Remove-SSOADMNAccountAssignment") == sum(s["action"] == "remove_assignment" for s in steps)
    assert text.count("Remove-MgGroupMemberByRef") == sum(s["action"] == "remove_group" for s in steps)


def test_queue_counts_and_page():
    q = client.get("/api/queue").json()
    assert q["identities"] == 2400
    assert all(q["counts"][e] > 0 for e in lifecycle.EVENTS)
    assert "Identity lifecycle desk" in client.get("/").text
    assert client.get("/api/identities/E99999").status_code == 404


def test_lambda_handler_takes_a_json_event():
    p = first("leaver")
    event = json.loads(json.dumps({"identity": directory.to_record(p)}))
    out = json.loads(json.dumps(lifecycle.lambda_handler(event)))
    assert out["event"] == "leaver" and out["steps"] == lifecycle.plan(p)


def test_app_checks():
    by_name = {a["name"]: [f["problem"] for f in a["findings"]] for a in apps.report()}
    assert any("MFA" in p for p in by_name["Partner document exchange"])
    assert any("expires in 12 days" in p for p in by_name["Service desk"])
    assert any("wildcard" in p for p in by_name["Programme reporting"])
    assert by_name["Staff portal"] == []
