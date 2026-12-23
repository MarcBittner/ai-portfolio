import pytest
from fastapi.testclient import TestClient

from idrd import core
from idrd.api import app

client = TestClient(app)


def test_drift_is_read_from_the_terraform():
    ids = {i["id"] for i in core.drift()}
    assert ids == {"member:aws-admins:raj.patel", "app_group:Tableau:contractors", "factor:github-signon",
                   "opal:prod-genomic-data-read", "missing:Slack:bioinformatics"}


@pytest.mark.parametrize("key", [i["id"] for i in core.drift()])
def test_adopting_an_item_clears_only_that_item(key):
    after = {i["id"] for i in core.drift(core.adopt(core.TF_FILES, key))}
    assert after == {i["id"] for i in core.drift()} - {key}


def test_pull_request_revert_keeps_code_and_adopt_flags_weakening():
    revert = core.pull_request({"factor:github-signon": "revert"})
    assert revert["diff"] == "" and revert["apply_changes"] == 1 and revert["verified"]
    taken = core.pull_request({"factor:github-signon": "adopt"})
    assert '+  factor_mode = "1FA"' in taken["diff"] and taken["second_reviewer"] and taken["verified"]


def test_leaver_keeps_manual_steps_open_until_ticked():
    plan = core.plan("leaver")
    assert plan["steps"][0]["action"].startswith("Suspend")
    manual = [s["id"] for s in plan["steps"] if s["manual"]]
    assert {s["system"] for s in plan["steps"] if s["manual"]} == {"Tableau", "Jamf / Snipe-IT"}
    assert not core.verify("leaver", [])["closed"]
    assert core.verify("leaver", manual)["closed"]


def test_mover_loses_old_access():
    actions = [(s["system"], s["action"]) for s in core.plan("mover")["steps"]]
    assert ("GitHub", "Deactivate account through SCIM") in actions


def _all(reviewer="sofia.marek", decision="revoke"):
    return {r["id"]: {"reviewer": reviewer, "decision": decision, "note": ""} for r in core.review_rows()}


def test_review_blocks_self_certification_and_missing_reasons():
    res = client.post("/api/review/evidence", json={"decisions": _all()})
    assert res.status_code == 422 and "own access" in res.json()["detail"]
    decisions = _all()
    decisions["r4"]["reviewer"] = "omar.haddad"
    decisions["r3"]["decision"] = "keep"
    assert "written reason" in client.post("/api/review/evidence", json={"decisions": decisions}).json()["detail"]


def test_review_evidence_covers_the_whole_population():
    decisions = _all()
    decisions["r4"]["reviewer"] = "omar.haddad"
    decisions["r1"] = {"reviewer": "sofia.marek", "decision": "keep", "note": "=cmd"}
    out = core.evidence(decisions)
    assert out["rows"] == len(out["csv"].splitlines()) - 1
    assert len(out["revocations"]) == out["rows"] - 1
    assert "'=cmd" in out["csv"]
    partial = {k: v for k, v in decisions.items() if k != "r8"}
    with pytest.raises(ValueError, match="not decided: r8"):
        core.evidence(partial)


def test_pages():
    assert client.get("/health").json()["ok"]
    assert "Terraform" in client.get("/").text
