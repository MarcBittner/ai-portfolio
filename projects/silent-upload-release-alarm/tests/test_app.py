import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alarmcheck.__main__ import main
from alarmcheck.app import app

client = TestClient(app)
GOOD = {"watch": "server", "above": 5, "datapoints": 3}


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Would your alarm stop a release" in client.get("/").text


def test_a_release_and_its_setting():
    answer = client.post("/api/release", json={**GOOD, "watch": "lost"}).json()
    assert answer["sentence"].startswith("Stopped at ")
    assert "datapoints_to_alarm = 3" in answer["terraform"]
    assert 'treat_missing_data  = "notBreaching"' in answer["terraform"]
    assert 'strategy             = "CANARY"' in answer["terraform"]


@pytest.mark.parametrize("change", [{"datapoints": 0}, {"datapoints": 6}, {"above": 900}, {"above": "ten"}, {"above": 2.5}, {"above": True}, {"watch": "cats"}])
def test_bad_input_gets_a_message(change):
    answer = client.post("/api/release", json={**GOOD, **change})
    assert answer.status_code == 422
    assert "must be" in answer.json()["error"]


@pytest.mark.parametrize("body", [b"", b"word", b"[1]", b"x" * 5000, b"[" * 400])
def test_rubbish_never_crashes(body):
    answer = client.post("/api/release", content=body)
    assert answer.status_code == 422 and answer.json()["error"]


def test_pipeline_step(tmp_path, capsys):
    path = tmp_path / "alarm.json"
    path.write_text(json.dumps({**GOOD, "may_miss": 3}))
    assert main([str(path)]) == 1
    path.write_text(json.dumps({"watch": "lost", "above": 10, "datapoints": 1, "may_miss": 10}))
    assert main([str(path)]) == 0
    path.write_text("{}")
    assert main([str(path)]) == 2
    capsys.readouterr()


def test_the_alarm_in_the_repository_is_still_good_enough(capsys):
    assert main([str(Path(__file__).parent.parent / "alarm.json")]) == 0
    capsys.readouterr()
