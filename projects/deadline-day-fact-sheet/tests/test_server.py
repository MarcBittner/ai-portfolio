import json
import threading
import urllib.error
import urllib.request

import pytest

from factsheet import server

FORBIDDEN = ["hamstring", "ankle", "sprain", "treatment", "walkthrough", "claim_medical", "claim_limit",
             "medical_to_coach", "24 minutes", "13:20", "1:20 PM", "x-1", "x-2"]


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    srv = server.make_server(("127.0.0.1", 0), tmp_path_factory.mktemp("db"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def get(base, path):
    try:
        with urllib.request.urlopen(base + path) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


SCOUT = ["/", "/health", "/api/start?reader=scout", "/api/sheet?reader=scout", "/api/check?reader=scout",
         "/api/run?reader=scout", "/api/proof?reader=scout", "/api/report?reader=scout&name=load", "/api/report?reader=scout&name=lineup",
         "/api/claims?reader=scout&fact=record", "/api/claims?reader=scout&fact=limit", "/api/sheet?reader=nurse",
         "/api/nothing", "/api/claims?reader=scout&fact=%27%3B--",
         *[f"/api/claims?reader=scout&fact={f}" for f in
           ["minutes", "threes", "pay", "height", "distance", "status"]]]


@pytest.mark.parametrize("path", SCOUT)
def test_nothing_restricted_in_any_answer_to_the_scout(base, path):
    status, body = get(base, path)
    assert status < 500
    assert [w for w in FORBIDDEN if w.lower() in body.lower()] == []


def test_the_scan_would_see_it_for_the_doctor(base):
    body = get(base, "/api/sheet?reader=doctor")[1]
    assert "hamstring" in body


def test_guessed_report_answers_like_an_unknown_one(base):
    a = get(base, "/api/report?reader=scout&name=lineup")
    assert a == get(base, "/api/report?reader=scout&name=zzz") and a[0] == 404


def test_the_line_under_the_sheet_comes_from_the_run(base):
    proof = json.loads(get(base, "/api/proof?reader=scout")[1])
    assert proof == {"records": 200, "yours": 0, "scout": 0, "reader": "scout"}


def test_health_and_headers(base):
    assert get(base, "/health")[0] == 200
    assert "fixed rules, no ai" in get(base, "/")[1].lower()
