from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from imagedesk import repo, slo
from imagedesk.api import app
from imagedesk.desk import BAD_TARGET, Desk, Refused

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)


def test_mirror_check_flags_age_and_hash():
    release = repo.build_release(NOW - timedelta(minutes=90), b"abc")
    result = repo.check_mirror(release, b"abd", repo.INDEX, NOW, 60)
    assert result["lag_minutes"] == 90
    assert len(result["problems"]) == 2
    assert repo.check_mirror(release, b"abc", repo.INDEX, NOW, 120)["ok"]
    with pytest.raises(ValueError):
        repo.parse_release("<html>404</html>")


def test_failed_region_blocks_promotion_until_held_then_fixed():
    desk = Desk()
    with pytest.raises(Refused, match="untested"):
        desk.promote(False)
    desk.run_tests()
    assert [t for t, s in desk.state.items() if s == "failed"] == [BAD_TARGET]
    with pytest.raises(Refused, match="blocked"):
        desk.promote(False)
    desk.promote(True)
    assert desk.state[BAD_TARGET] == "held"
    assert list(desk.state.values()).count("published") == len(desk.targets) - 1
    desk.fix_image()
    desk.run_tests()
    desk.promote(False)
    assert set(desk.state.values()) == {"published"}


@pytest.mark.parametrize("fault", ["stale", "corrupt"])
def test_broken_mirror_pages_and_runbook_clears_it(fault):
    desk = Desk()
    desk.break_mirror("aws/eu-west-1", fault)
    assert desk.slos()[0]["alert"] == "page"
    desk.run_tests()
    assert desk.state["aws/eu-west-1/amd64"] == "failed"
    with pytest.raises(Refused, match="Next step"):
        desk.runbook("resync")
    with pytest.raises(Refused):
        desk.postmortem()
    for step in slo.RUNBOOK:
        desk.runbook(step["id"])
    assert desk.slos()[0]["alert"] != "page"
    assert all(desk.mirror_report(m)["ok"] for m in desk.mirrors)
    assert "error budget" in desk.postmortem()


def test_redirect_lets_the_region_pass_tests():
    desk = Desk()
    desk.break_mirror("aws/eu-west-1", "stale")
    desk.runbook("confirm")
    desk.runbook("redirect")
    desk.run_tests()
    assert desk.state["aws/eu-west-1/amd64"] == "passed"


def test_burn_rate_needs_both_windows():
    assert slo.firing({60: 0.2, 5: 0.0, 360: 0.0, 30: 0.0}, 0.995) is None
    assert slo.firing({60: 0.2, 5: 0.2, 360: 0.0, 30: 0.0}, 0.995).severity == "page"


def test_committed_alert_rules_match_the_slo_code():
    assert (Path(__file__).parents[1] / "infra" / "alert-rules.yaml").read_text() == slo.prometheus_rules()


def test_api():
    client = TestClient(app)
    client.post("/api/reset")
    assert client.get("/health").json() == {"status": "ok"}
    assert "Cloud image publish desk" in client.get("/").text
    assert client.post("/api/promote", json={}).status_code == 409
    assert len(client.post("/api/test").json()["targets"]) == 18
    assert "imagedesk_mirror_lag_minutes" in client.get("/metrics").text
