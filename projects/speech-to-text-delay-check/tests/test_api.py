import json

import pytest
from fastapi.testclient import TestClient

from sttdelay.api import ROOT, create_app
from sttdelay.score import count_errors
from sttdelay.verdict import WAYS

RESULTS = ROOT / "results" / "measurements.json"
DATA = json.loads(RESULTS.read_text())
client = TestClient(create_app())


def test_every_single_time_is_kept():
    sentences, rounds = DATA["speech"]["sentences"], DATA["rounds"]
    assert sentences >= 100 and rounds >= 3
    for way in WAYS:
        for speakers in ("1", "2", "4", "8"):
            times = DATA["times_ms"][way][speakers]
            assert len(times) == rounds
            assert all(len(r) == sentences and min(r) > 0 for r in times)


def test_the_wrong_word_counts_follow_from_the_recorded_texts():
    for way in WAYS:
        for speakers, heard in DATA["heard"][way].items():
            assert count_errors(DATA["said"], heard) == (DATA["errors"][way][speakers], DATA["ref_words"])


def test_verdict_and_ten_recordings():
    out = client.get("/api/verdict", params={"speakers": 2, "limit_ms": 5000}).json()
    assert [r["way"] for r in out["rows"]] == WAYS
    assert len(out["listen"]) == 10
    for clip in out["listen"]:
        assert sum(len(line["ways"]) for line in clip["lines"]) == 4
        reply = client.get(f"/audio/{clip['file']}")
        assert reply.status_code == 200 and len(reply.content) < 200_000


@pytest.mark.parametrize("params", [
    {"speakers": 3, "limit_ms": 1000},
    {"speakers": 1, "limit_ms": 200},
    {"speakers": 1, "limit_ms": 90000},
    {"speakers": "many", "limit_ms": 1000},
    {},
])
def test_input_outside_the_controls_is_refused(params):
    assert client.get("/api/verdict", params=params).status_code == 422


def test_health_page_and_method():
    assert client.get("/health").json() == {"ok": True, "measured": True}
    assert "<h1>" in client.get("/").text
    assert client.get("/api/about").json()["speech"]["licence"] == "CC BY 4.0"


def test_without_a_result_file_the_page_is_told_so_and_health_still_answers(tmp_path):
    bare = TestClient(create_app(results=tmp_path / "none.json"))
    assert bare.get("/health").json() == {"ok": True, "measured": False}
    reply = bare.get("/api/verdict", params={"speakers": 1, "limit_ms": 1000})
    assert reply.status_code == 409 and "measure.py" in reply.json()["detail"]


def test_files_outside_the_web_folder_are_not_served():
    for path in ("/results/measurements.json", "/..%2fresults%2fmeasurements.json", "/%2e%2e/measure.py"):
        assert client.get(path).status_code == 404
