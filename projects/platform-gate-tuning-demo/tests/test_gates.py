import pytest
from fastapi.testclient import TestClient

from gatedesk import core
from gatedesk.api import app

client = TestClient(app)
ALL = lambda mode: {i: mode for i in core.IDS}  # noqa: E731


def test_suggestion_blocks_fewer_good_builds_than_blocking_everything():
    strict = core.replay(ALL("block"))
    warn = core.replay(ALL("warn"))
    tuned = core.recommend()
    mine = core.replay(tuned["modes"], tuned["quiet"])
    assert mine["false_blocked"] < strict["false_blocked"] / 2
    assert mine["faults_shipped"] < warn["faults_shipped"]
    assert "off" not in tuned["modes"].values()


def test_warn_records_but_does_not_enforce_and_off_has_no_evidence():
    assert {r["status"] for r in core.replay(ALL("warn"))["evidence"]} == {"recorded, not enforced"}
    assert {r["status"] for r in core.replay(ALL("off"))["evidence"]} == {"no evidence"}
    assert core.replay(ALL("warn"))["blocked"] == 0


def test_own_results_and_wrong_input():
    body = {"csv": "build,gate,verdict\n1,deps,false\n2,secrets,real\n3,tests,pass"}
    got = client.post("/api/replay", json=body).json()
    assert (got["builds"], got["false_blocked"], got["faults_shipped"]) == (3, 1, 0)
    bad = client.post("/api/replay", json={"csv": "1,nosuch,real"})
    assert bad.status_code == 422 and bad.json()["detail"].startswith("csv: line 1: gate must be")


@pytest.mark.parametrize("path", ["/", "/health", "/api/gates"])
def test_pages_answer(path):
    assert client.get(path).status_code == 200
