import copy

from fastapi.testclient import TestClient

from releasetrain import engine
from releasetrain.api import app

P = {"type": "promote"}
FIX = [{"type": "fix", "value": v} for v in engine.FIXES]


def approve(who):
    return {"type": "approve", "value": who}


def fix(name):
    return {"type": "fix", "value": name}


def stage(actions):
    return [s["id"] for s in engine.replay(actions)["stages"] if s["state"] == "done"][-1]


def failed(release, target, approver="sec.haddad"):
    return {g["key"] for g in engine.gates(release, target, approver) if not g["ok"]}


def test_the_release_as_merged_is_refused():
    view = engine.replay([P])
    assert view["message"] == "Refused: 2 gates failed."
    assert stage([P]) == "dev"


def test_every_stage_is_reached_after_fixes_and_approvals():
    actions = [fix("sign"), fix("contract"), P, fix("patch"), fix("secret"),
               approve("lead.okafor"), P, fix("digest"), fix("model"), fix("sync"),
               approve("sec.haddad"), P]
    assert stage(actions) == "gov"


def test_the_author_cannot_approve_their_own_change():
    base = [fix("sign"), fix("contract"), P, fix("patch"), fix("secret")]
    assert stage([*base, approve(engine.AUTHOR), P]) == "staging"
    assert stage([*base, approve("lead.okafor"), P]) == "commercial"


def test_an_approval_counts_for_one_stage_only():
    actions = [*FIX, P, approve("lead.okafor"), P, P]
    assert stage(actions) == "commercial"


def test_government_region_holds_each_fault_it_is_meant_to_hold():
    assert failed(engine.START, "gov") == {"artifact", "signature", "vulnerabilities", "migrations",
                                           "secrets", "model", "drift"}


def test_a_plan_of_action_passes_government_only_within_30_days():
    release = copy.deepcopy(engine.START)
    engine.apply_fix(release, "poam")
    assert "vulnerabilities" not in failed(release, "gov")
    assert "vulnerabilities" in failed(release, "commercial")
    release["findings"][0]["poam_days"] = 31
    assert "vulnerabilities" in failed(release, "gov")


def test_an_edited_record_breaks_the_chain():
    records = engine.replay([P, fix("sign")])["log"]
    assert engine.verify(records) is None
    records[1]["event"] = "nothing was refused"
    assert engine.verify(records) == 2


def test_a_literal_secret_never_reaches_the_page():
    assert "correct-horse-demo" not in str(engine.replay([P]))


def test_api_answers():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert "guided tour" in client.get("/").text
    assert client.post("/api/view", json={"actions": [P]}).json()["message"].startswith("Refused")
    assert "Chain check: intact" in client.post("/api/evidence", json={}).text
    assert client.post("/api/tamper", json={"record": 1}).json() == {"edited": 1, "broken_at": 1}
    assert client.post("/api/view", json={"actions": [{"type": "drop"}]}).status_code == 422
