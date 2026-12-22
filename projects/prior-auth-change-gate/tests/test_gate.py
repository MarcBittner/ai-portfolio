import pytest
from fastapi.testclient import TestClient

from authgate import cases, changes, logic, policy
from authgate.app import app

client = TestClient(app)


def test_main_gets_every_golden_case_right():
    for request, expected, _ in cases.AUTH_GOLDEN:
        assert logic.decide_current(request) == expected
    for request, expected, _ in cases.CODE_GOLDEN:
        assert logic.map_current(request) == expected


@pytest.mark.parametrize(
    "change_id,blocked",
    [("PA-412", True), ("PA-415", True), ("RA-198", True), ("PA-420", True), ("PA-421", False), ("PA-423", False)],
)
def test_checks_block_the_harmful_changes_only(change_id, blocked):
    assert client.post(f"/api/changes/{change_id}/verify").json()["blocked"] is blocked


def test_boundary_change_denies_a_member_at_exactly_six_weeks():
    out = changes.verify(changes.find("PA-412"))
    row = next(r for r in out["rows"] if r["member"] == "M-1001")
    assert (row["expected"], row["after"]) == ("approve", "deny")
    assert out["forecast"]["denied_after"] > out["forecast"]["denied_before"]


def test_cached_lookup_is_only_wrong_across_model_years():
    assert logic.map_cached(cases.CODE_GOLDEN[1][0]) == "HCC 19"
    assert changes.verify(changes.find("RA-198"))["blocked"]


def test_log_scan_names_what_leaked_and_leaves_no_handler_behind():
    out = changes.verify(changes.find("PA-420"))
    assert len(out["findings"]) == 3
    assert not logic.log.handlers


def test_tiers_and_diff():
    listed = {c["id"]: c["tier"] for c in client.get("/api/changes").json()}
    assert listed["PA-423"] == "trust"
    assert listed["PA-421"] == "verify"
    diff = client.get("/api/changes/PA-412").json()["diff"]
    assert any(line.startswith("+") and "> 6" in line for line in diff)


def test_replay_shows_the_trade_off():
    mine, everyone, checks_only, none = (r for r in policy.compare()["rows"])
    assert mine["hours"] < everyone["hours"]
    assert mine["escaped"] < checks_only["escaped"] <= none["escaped"]
    assert none["caught"] == 0
    assert mine["caught"] + mine["escaped"] == sum(c["defect"] for c in policy.history())
    assert "golden cases" in policy.compare(golden=False)["note"]


def test_http_surface():
    assert client.get("/health").json() == {"status": "ok"}
    assert "prior auth" in client.get("/").text
    assert client.get("/api/changes/NOPE").status_code == 404
    assert client.get("/api/replay?over_lines=-1").status_code == 422
