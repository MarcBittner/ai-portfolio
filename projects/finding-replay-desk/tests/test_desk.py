import pytest
from fastapi.testclient import TestClient

from replaydesk import core, target
from replaydesk.api import app

client = TestClient(app)
EXPLOITABLE = ["sqli", "idor", "traversal", "xss"]


@pytest.mark.parametrize("key", EXPLOITABLE)
def test_attack_works_before_and_fails_after_the_fix(key):
    assert core.replay(key)["verdict"] == "confirmed"
    assert core.replay(key, fixed=True)["verdict"] == "fixed"


def test_fix_that_breaks_the_feature_is_not_accepted(monkeypatch):
    monkeypatch.setattr(target, "record_fixed", lambda *_: None)
    assert core.replay("idor", fixed=True)["verdict"] == "broken fix"


def test_reports_are_merged_and_noise_is_lowered():
    board = core.board()
    assert board["reports"] == 8 and len(board["findings"]) == 6
    by_key = {f["key"]: f for f in board["findings"]}
    assert [s["tool"] for s in by_key["sqli"]["sources"]] == ["SonarQube", "Tenable"]
    assert (by_key["md5"]["replay"]["verdict"], by_key["md5"]["severity"]) == ("false positive", "low")
    assert by_key["dep"]["replay"]["verdict"] == "not reachable"


def test_gate_blocks_until_every_confirmed_finding_is_fixed():
    assert sorted(client.get("/api/board").json()["gate"]["blocking"]) == sorted(EXPLOITABLE)
    some = client.get("/api/board", params={"fixed": EXPLOITABLE[:3]}).json()["gate"]
    assert some == {"passed": False, "blocking": ["xss"]}
    assert client.get("/api/board", params={"fixed": EXPLOITABLE}).json()["gate"]["passed"]


def test_log_search_and_ticket():
    assert len(core.log_hits("sqli")) == 1 and len(core.log_hits("traversal")) == 1 and len(core.log_hits("idor")) == 1
    ticket = client.get("/api/findings/sqli/ticket").json()
    assert ticket["due_in_days"] == 2 and "incident" in ticket["description"]
    assert client.get("/api/findings/nope/ticket").status_code == 404


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Finding replay desk" in client.get("/").text
