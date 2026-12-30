from fastapi.testclient import TestClient

from cutdesk.api import app

client = TestClient(app)


def plan(**body):
    return client.post("/api/plan", json=body).json()


def cut(state, cid):
    return next(c for c in state["cuts"] if c["id"] == cid)


def approve(cid, by="D. Osei", **body):
    stamp = cut(plan(picked=[cid], **body), cid)["stamp"]
    return {cid: {"by": by, "stamp": stamp}}


def test_two_cuts_that_each_pass_are_stopped_together():
    assert cut(plan(), "api-size")["verdict"] == "agent"
    assert cut(plan(), "api-replicas")["verdict"] == "agent"
    state = plan(picked=["api-size", "api-replicas"])
    assert cut(state, "api-size")["status"] == "planned"
    assert cut(state, "api-replicas")["status"] == "dropped"
    assert state["saved"] == 4300


def test_a_blocked_cut_is_not_counted_even_with_a_name_on_it():
    for cid in ("db-standby", "log-retention", "analytics-nodes"):
        state = plan(picked=[cid], approvals=approve(cid))
        assert cut(state, cid)["status"] == "dropped"
        assert state["saved"] == 0


def test_owner_cut_waits_for_a_name_and_new_numbers_void_the_yes():
    assert cut(plan(picked=["runners-spot"]), "runners-spot")["status"] == "waiting"
    yes = approve("runners-spot")
    state = plan(picked=["runners-spot"], approvals=yes)
    assert state["saved"] == 11500
    assert "approved by D. Osei" in state["update"]
    later = plan(picked=["runners-spot"], approvals=yes, growth=30)
    assert later["voided"] == ["runners-spot"]
    assert later["saved"] == 0


def test_low_error_budget_needs_an_owner():
    assert cut(plan(), "preview-idle")["verdict"] == "owner"
    healthy = plan(services={"sandbox": {"peak": 22, "budget": 80}})
    assert cut(healthy, "preview-idle")["verdict"] == "agent"


def test_wrong_input_names_the_field_and_the_page_serves():
    r = client.post("/api/plan", json={"limit": 500})
    assert r.status_code == 422 and r.json()["detail"].startswith("limit:")
    r = client.post("/api/plan", json={"picked": ["nope"]})
    assert r.status_code == 422 and r.json()["detail"].startswith("picked:")
    assert "Guided tour" in client.get("/").text
