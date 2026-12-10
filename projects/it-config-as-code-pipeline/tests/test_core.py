import pytest
from fastapi.testclient import TestClient

from itcac import api, evaluate, narrate, pipeline, review


def test_eval_passes():
    assert evaluate.evaluate()["pass"]


def test_sample_pull_requests():
    p = pipeline.Pipeline()
    got = {k: review.run(v, p.git)["verdict"] for k, v in review.PULL_REQUESTS.items()}
    assert got == {"pr-41": "stage", "pr-42": "block", "pr-43": "ready", "pr-44": "stage", "pr-45": "block"}


def test_merge_needs_an_owner_who_is_not_the_author():
    p = pipeline.Pipeline()
    pr = review.PULL_REQUESTS["pr-43"]
    with pytest.raises(pipeline.Refused, match="own change"):
        p.merge(pr, ["marco"])
    with pytest.raises(pipeline.Refused, match="priya"):
        p.merge(pr, ["sam"])
    assert p.merge(pr, ["priya"])["applied"] == "all"
    assert p.git["okta.session_hours"] == 8 and p.log_intact()
    p.log[0]["what"] = "edited"
    assert not p.log_intact()


def test_blocked_never_merges_and_staged_does_not_change_everyone():
    p = pipeline.Pipeline()
    with pytest.raises(pipeline.Refused):
        p.merge(review.PULL_REQUESTS["pr-42"], ["sam"])
    assert p.merge(review.PULL_REQUESTS["pr-41"], ["priya"])["applied"] == "pilot"
    assert p.git["okta.admin_factor"] == "push"


def test_drift_revert_and_adopt():
    p = pipeline.Pipeline()
    assert len(p.drift()) == 4
    assert review.run(p.adopt_pr("gworkspace.external_sharing"), p.git)["verdict"] == "block"
    assert review.run(p.adopt_pr("intune.grace_days"), p.git)["verdict"] == "ready"
    p.revert("jamf.filevault_required", "marco")
    assert len(p.drift()) == 3


def test_expiry_order_and_gaps():
    e = pipeline.expiry()
    assert e[0]["status"] == "urgent" and next(c for c in e if c["id"] == "tls-intranet")["gaps"] == ["no owner", "no runbook"]


def test_model_text_is_checked():
    pr = review.PULL_REQUESTS["pr-42"]
    f = narrate.facts(pr, review.run(pr, pipeline.Pipeline().git))
    assert not narrate.verify("It affects 900 people. Revert to undo.", f)[0]
    assert not narrate.verify("This is safe to merge. Revert to undo.", f)[0]
    assert narrate.verify("Files could be shared with anyone. The way to undo it is not written.", f)[0]


def test_api():
    c = TestClient(api.app)
    assert c.get("/health").json()["status"] == "ok"
    c.post("/api/reset")
    pr = review.PULL_REQUESTS["pr-43"]
    assert c.post("/api/check", json=pr).json()["verdict"] == "ready"
    assert c.post("/api/merge", json={"pr": pr, "approvers": ["marco"]}).status_code == 409
    assert c.post("/api/merge", json={"pr": pr, "approvers": ["priya"]}).status_code == 200
    assert c.get("/api/log").json()["intact"]
    assert "pipeline" in c.get("/").text.lower()
