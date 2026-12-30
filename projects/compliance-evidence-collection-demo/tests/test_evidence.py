import pytest
from fastapi.testclient import TestClient

from evidence import core, sources
from evidence.api import app

client = TestClient(app)


def state(*actions):
    body = [a if isinstance(a, dict) else {"type": a} for a in actions]
    return client.post("/api/state", json={"actions": body}).json()


def cell(view, control, tenant):
    return next(r for r in view["matrix"] if r["control"] == control)["cells"][tenant]


def ticket(view, tenant, control):
    return next(t for t in view["tickets"] if (t["tenant"], t["control"]) == (tenant, control))


def test_one_collection_judges_every_control_and_opens_one_ticket_each():
    view = state("collect")
    assert cell(view, "3.5.3", "aster")["findings"] == ["casey"]
    assert cell(view, "3.5.3", "birch")["status"] == "met"
    assert len(view["tickets"]) == 5
    assert view["stats"]["rate limit waits"] > 0 and view["stats"]["tokens renewed"] > 0


def test_running_again_adds_no_copies():
    view = state("collect", "collect")
    assert view["stats"]["new versions"] == 0
    assert len(view["tickets"]) == 5


def test_ticket_stays_open_until_evidence_shows_the_fix():
    before = ticket(state("collect"), "aster", "3.5.3")["id"]
    fixed = state("collect", {"type": "fix", "ticket": before})
    assert ticket(fixed, "aster", "3.5.3")["state"] == "open"
    after = state("collect", {"type": "fix", "ticket": before}, "collect")
    assert ticket(after, "aster", "3.5.3")["state"] == "resolved"
    assert cell(after, "3.5.3", "aster") == {**cell(after, "3.5.3", "aster"), "status": "met", "version": 2}


def test_ticket_closed_by_hand_without_a_fix_reopens():
    first = ticket(state("collect"), "aster", "3.5.3")["id"]
    view = state("collect", {"type": "close", "ticket": first}, "collect")
    assert ticket(view, "aster", "3.5.3")["state"] == "open"
    assert any("reopened" in line for line in view["log"])


def test_every_fix_clears_its_control():
    actions = ["collect"] + [{"type": "fix", "ticket": t["id"]} for t in state("collect")["tickets"]] + ["collect"]
    view = state(*actions)
    assert {t["state"] for t in view["tickets"]} == {"resolved"}


def test_a_silent_source_makes_evidence_stale_and_never_met():
    view = state("collect", "outage", "collect")
    assert {cell(view, "3.14.2", t)["status"] for t in view["tenants"]} == {"stale"}
    assert len(view["alerts"]) == 3
    assert {cell(state("outage", "collect"), "3.14.2", t)["status"] for t in view["tenants"]} == {"no evidence"}


def test_only_allowed_fields_are_kept():
    pack = client.post("/api/pack", json={"actions": [{"type": "collect"}], "tenant": "aster"}).text
    for private in ("mailPreview", "openFiles", "typedCommands", "4471", "555-0100"):
        assert private not in pack


def test_a_tenant_credential_cannot_read_another_tenant():
    vendor = sources.Vendor(sources.fresh_world(), "identity", core.Clock())
    token = vendor.login("aster")
    with pytest.raises(sources.Forbidden):
        vendor.page(token, "birch", 0)


def test_too_many_actions_are_refused():
    body = {"actions": [{"type": "collect"}] * (core.MAX_ACTIONS + 1)}
    assert client.post("/api/state", json=body).status_code == 422
