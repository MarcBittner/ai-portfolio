import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from filerdesk import main

ROOM = "a1" * 10


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    with TestClient(main.app) as c:
        yield c


def auth(api, role, room=ROOM):
    answer = api.post("/v1/token", json={"role": role, "room": room})
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


def test_scopes_are_held(api):
    filer, examiner = auth(api, "filer"), auth(api, "examiner-a")
    token = api.get("/v1/applications/FA-1001", headers=examiner).json()["token"]
    assert api.get("/v1/applications/FA-1001", headers=filer).json()["token"] is None
    body = {"token": token, "choice": "APPROVE"}
    refused = api.post("/v1/applications/FA-1001/decision", json=body, headers=filer)
    assert refused.status_code == 403 and "applications:decide" in refused.json()["detail"]
    assert api.post("/v1/applications/FA-1001/redrive", headers=examiner).status_code == 403
    assert api.get("/v1/audit/verify", headers=examiner).status_code == 403
    assert api.post("/v1/applications/FA-1001/decision", json=body, headers=examiner).status_code == 200


def test_tokens_that_are_not_ours(api):
    good = auth(api, "examiner-a")["Authorization"]
    head, claims, _ = good.split(".")
    late = main.tokens.issue("examiner-a", ROOM, life=-1)
    for bad in ("", "Bearer x", f"{head}.{claims}.AAAA", f"Bearer {late}"):
        assert api.get("/v1/applications", headers={"Authorization": bad}).status_code == 401


def test_a_replacement_between_reading_and_deciding(api):
    examiner = auth(api, "examiner-a")
    token = api.get("/v1/applications/FA-1001", headers=examiner).json()["token"]
    assert api.post("/v1/demo/applications/FA-1001/break", json={"kind": "replace"}, headers=examiner).status_code == 200
    late = api.post("/v1/applications/FA-1001/decision", json={"token": token, "choice": "APPROVE"}, headers=examiner)
    assert late.status_code == 409 and late.json()["version"] == 2


def test_wrong_input_is_answered_in_words(api):
    filer = auth(api, "filer")
    key = {**filer, "Idempotency-Key": "k" * 10}
    form = {"entity": "New Fund LLC", "signer": "Ana Ruiz", "tax_number": "12-34"}
    bad = api.post("/v1/applications", json={"form": form, "document": "x"}, headers=key)
    assert bad.status_code == 422 and bad.json()["detail"] == "The tax number needs nine digits, for example 84-2917365."
    assert api.post("/v1/applications", content=b"x" * 70_000, headers=key).status_code == 413
    assert api.post("/v1/applications", content=b"{", headers=key).status_code == 422
    assert api.get("/v1/applications/FA-9999", headers=filer).status_code == 404
    form["tax_number"] = "123456789"
    good = api.post("/v1/applications", json={"form": form, "document": "x"}, headers=key)
    assert good.status_code == 201 and good.json()["number"] == "FA-1007"
    assert api.get("/v1/applications/FA-1007", headers=filer).json()["status"] == "MUST_RETURN"


def test_health_and_headers(api):
    assert api.get("/health").status_code == 200
    answer = api.get("/v1/applications", headers=auth(api, "support"))
    assert answer.headers["cache-control"] == "private, no-store"


def test_the_break_button_names_the_version_that_arrived(api):
    examiner = auth(api, "examiner-a")
    path = "/v1/demo/applications/FA-1001/break"
    assert [api.post(path, json={"kind": "replace"}, headers=examiner).json()["version"] for _ in range(2)] == [2, 3]


def test_bad_fields_are_named_in_plain_words(api):
    key = {**auth(api, "filer"), "Idempotency-Key": "k" * 10}
    form = {"entity": "!!", "signer": "x" * 121, "tax_number": "123456789"}
    bad = api.post("/v1/applications", json={"form": form, "document": ""}, headers=key)
    assert bad.status_code == 422 and bad.json()["detail"] == (
        "Applicant needs at least one letter or digit. Person signing can have at most 120 characters. Document is empty."
    )
    form = {"entity": "New Fund LLC", "signer": "Ana Ruiz", "tax_number": "123456789"}
    raw = json.dumps({"form": form, "document": "\ud800"})
    assert api.post("/v1/applications", content=raw, headers=key).status_code == 422
    broken = api.post("/v1/applications", content=b"{", headers={**key, "Content-Type": "application/json"})
    assert broken.json()["detail"] == "The request is not valid JSON."


def test_two_first_requests_both_see_all_samples(api):
    who = auth(api, "examiner-a", "b2" * 10)
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda _: api.get("/v1/applications", headers=who).json(), range(6)))
    assert [len(a) for a in answers] == [6] * 6
    assert {a[-1]["status"] for a in answers} == {"APPROVED"}
