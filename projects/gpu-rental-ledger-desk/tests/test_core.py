import pytest
from fastapi.testclient import TestClient

from rentaldesk import core
from rentaldesk.api import app

RIVAL = {"type": "rent", "who": "rival", "host": "amber", "gpus": 4, "kind": "spot", "bid": 300_000}
HOUR = {"type": "tick", "minutes": 60}


def row(view, key):
    return next(i for i in view["instances"] if i["id"] == key)


def test_higher_bid_preempts_and_raising_wins_back():
    out = core.replay([RIVAL])
    assert row(out, "i1")["state"] == "paused" and row(out, "i5")["state"] == "running"
    back = core.replay([RIVAL, {"type": "bid", "instance": "i1", "bid": 310_000}])
    assert row(back, "i1")["state"] == "running" and row(back, "i5")["state"] == "paused"


def test_paused_instance_pays_storage_only():
    out = core.replay([RIVAL, HOUR])
    mine = next(r for r in out["reports"] if r["instance"] == "i1")
    assert mine["charged"] == core.STORAGE


def test_repeated_report_is_billed_once():
    once, twice = core.replay([HOUR]), core.replay([HOUR, {"type": "resend"}])
    assert twice["balances"] == once["balances"]
    assert twice["reports"][0]["result"] == "duplicate: ignored"


def test_late_report_is_billed_at_the_price_of_that_time():
    late = core.replay([{"type": "link", "host": "amber", "up": False}, HOUR, RIVAL, {"type": "link", "host": "amber", "up": True}])
    assert next(r for r in late["reports"] if r["instance"] == "i1")["charged"] == 240_000 * 4 + core.STORAGE


def test_host_cannot_bill_time_that_has_not_happened():
    out = core.replay([{"type": "overclaim", "instance": "i1"}])
    assert out["reports"][0]["result"].startswith("rejected") and out["reports"][0]["charged"] == 0


def test_credit_never_goes_negative_and_the_ledger_balances():
    out = core.replay([{"type": "tick", "minutes": 240}] * 4)
    assert out["balances"]["credit:you"] == 0 and out["short"]["you"] > 0
    assert out["ledger_sum"] == 0
    assert all(i["state"] == "stopped" for i in out["instances"] if i["who"] == "you")


def test_a_bad_last_action_is_explained_and_changes_nothing():
    out = core.replay([{"type": "bid", "instance": "i1", "bid": 10}])
    assert "lowest" in out["error"] and row(out, "i1")["rate"] == 240_000


def test_api_refuses_an_unknown_action():
    client = TestClient(app)
    assert client.post("/api/replay", json={"actions": [{"type": "nope"}]}).status_code == 422
    assert client.post("/api/replay", json={"actions": []}).json()["ledger_sum"] == 0
    assert client.get("/").status_code == 200
