import pytest
from fastapi.testclient import TestClient

from benchreplay.app import app

client = TestClient(app)
KEYS = [r["key"] for r in client.get("/api/runs").json()]


def test_eight_runs_and_the_chosen_one_shows_its_three_steps():
    assert len(KEYS) == 8
    first = client.get("/api/runs").json()[0]
    assert [(s["passed"], s["value"]) for s in first["steps"]][2] == (False, "43.9 ms")
    assert [s["passed"] for s in first["steps"]] == [True, True, False]


def test_chosen_run_reads_as_promised():
    r = client.post("/api/runs/sat-0214/check").json()
    assert r["sentence"] == (
        "Our software: it fails at 6 of 100 moments of the power cut. "
        "Do not rerun it: three reruns would all come back green 83 times out of 100."
    )
    assert r["goes_to"] == "the flight software team"
    assert len(r["evidence"]) == 3 and len(r["moments"]) == 100
    assert r["moment"] == 13 and r["replayed"]["wait"] == 43.9
    assert r["moments"][20]["wait"] == 33.9 and not r["moments"][20]["red"]


@pytest.mark.parametrize("key", KEYS)
def test_every_run_answers_and_offers_its_files(key):
    r = client.post(f"/api/runs/{key}/check")
    assert r.status_code == 200
    body = r.json()
    for text in (body["sentence"], body["goes_to"], *body["evidence"]):
        assert "None" not in text and "null" not in text
    note = client.get(f"/api/runs/{key}/note.txt")
    assert note.status_code == 200 and "made up" in note.text and "None" not in note.text
    assert client.get(f"/api/runs/{key}/recording.bin").content[:1] == b"\x08"


def test_a_bench_note_names_the_part_and_both_values():
    text = client.get("/api/runs/sat-1652/note.txt").text
    assert "network switch, bench 2" in text and "Promised: at most 0.70 ms" in text
    assert "WHAT DIFFERS FROM THE RELEASED BUILD" in text


def test_unknown_run_and_health():
    assert client.post("/api/runs/nope/check").status_code == 404
    assert client.get("/api/runs/nope/note.txt").status_code == 404
    assert client.get("/health").status_code == 200
    assert client.get("/api/summary").json()["weekend"]["runs"] == 24
