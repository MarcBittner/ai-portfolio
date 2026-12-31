import pytest
from conftest import ROOT
from fastapi.testclient import TestClient

from gate.app import CHANGES, app
from gate.recorded import diff_for


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GATE_WORK", str(tmp_path_factory.mktemp("app") / "work"))
        with TestClient(app) as client:
            yield client


def test_page_health_and_changes(client):
    assert client.get("/health").status_code == 200
    assert "Check this change" in client.get("/").text
    assert [c["key"] for c in client.get("/api/changes").json()] == list(CHANGES)


def test_one_visitors_extra_incident_is_not_seen_by_another(client):
    ask = lambda last_week: client.post("/api/check", json={"change": "own-items", "lastWeek": last_week}).json()
    assert ask(True)["verdict"] == "stopped"
    assert ask(False)["verdict"] == "ready"


def test_only_the_offered_changes_can_be_checked(client):
    assert client.post("/api/check", json={"change": "../../etc", "lastWeek": False}).status_code == 422
    assert client.post("/api/check", json={"change": "x" * 10_000}).status_code == 422


@pytest.mark.parametrize("folder", sorted(ROOT.glob("changes*/*")), ids=lambda f: f.name)
def test_each_diff_is_exactly_what_the_model_answered(history, folder):
    assert diff_for((folder / "answer.md").read_text(), history.repo) == (folder / "change.diff").read_text()
