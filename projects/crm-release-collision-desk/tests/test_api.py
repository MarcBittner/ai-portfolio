import copy

import pytest
from fastapi.testclient import TestClient

from releasedesk.main import app

client = TestClient(app)


@pytest.fixture
def ws():
    return client.get("/api/sample").json()


def post(path, ws, included=(), fixes=()):
    return client.post(path, json={"workspace": ws, "included": list(included), "fixes": list(fixes)})


def test_the_guided_path(ws):
    ids = [c["id"] for c in ws["changes"]]
    first = post("/api/check", ws, ids).json()
    assert first["verdict"] == "stop" and len(first["issues"]) == 6
    silent = [i for i in first["issues"] if not i["loud"]]
    assert len(silent) == 4
    best = post("/api/best", ws).json()
    r = post("/api/check", ws, best["included"], best["fixes"]).json()
    assert r["verdict"] == "go" and r["over"] == [] and r["saves"] == 10
    assert r["confirm"]


def test_two_visitors_do_not_meet(ws):
    mine = copy.deepcopy(ws)
    mine["admins"]["Tobias"] = 0
    assert "CR-105" not in post("/api/best", mine).json()["included"]
    assert "CR-105" in post("/api/best", ws).json()["included"]


def test_answers_are_not_cached(ws):
    assert post("/api/check", ws).headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize(
    ("spoil", "word"),
    [
        (lambda w: w["changes"][0].update(hours=-1), "greater than or equal"),
        (lambda w: w["changes"].append(w["changes"][0]), "same number"),
        (lambda w: w["org"].update({f"f{i}.json": "{}" for i in range(200)}), "more than 150 files"),
        (lambda w: w.update(records="Id\n" + "x\n" * 400), "more than 300 records"),
        (lambda w: w.pop("events"), "required"),
    ],
)
def test_bad_input_is_a_sentence(ws, spoil, word):
    spoil(ws)
    r = post("/api/check", ws)
    assert r.status_code == 422 and word in r.json()["detail"]


def test_too_large():
    assert client.post("/api/check", content=b"x" * 1_600_000).status_code == 413


@pytest.mark.parametrize("records", ["", "Id", "Id,Premium__c\nA,lots", "nothing,useful\n1,2"])
def test_odd_records_do_not_break_it(ws, records):
    ws["records"] = records
    assert post("/api/check", ws, ["CR-101", "CR-105"]).status_code == 200


def test_no_file_of_a_visitor_stays_in_memory(ws):
    from releasedesk.artefacts import read

    post("/api/check", ws, ["CR-101"])
    post("/api/best", ws)
    assert read.cache_info().currsize == 0
