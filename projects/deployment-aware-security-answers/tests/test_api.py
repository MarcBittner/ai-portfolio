import pytest
from fastapi.testclient import TestClient

from answerdesk import api
from answerdesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def test_refusal_reaches_the_reader_with_its_reason():
    r = client.post("/api/customers/harrow/send")
    assert r.status_code == 409 and "8 drafts" in r.json()["detail"]


def test_unknown_names_and_values():
    assert client.get("/api/desk?customer=nobody").status_code == 404
    assert client.post("/api/customers/harrow/fix?topic=nothing").status_code == 404
    assert client.post("/api/customers/harrow/move", json={"model": "moon"}).status_code == 422
    assert client.post("/api/customers/harrow/rule", json={"rule": "no_access", "on": True}).status_code == 404
    assert client.post("/api/requests/999/first").status_code == 404


def test_note_needs_a_reply_then_says_who_wrote_it():
    assert client.post("/api/customers/harrow/note", json={"audience": "CISO"}).status_code == 409
    client.post("/api/customers/harrow/fix")
    client.post("/api/customers/harrow/send")
    note = client.post("/api/customers/harrow/note", json={"audience": "CISO"}).json()
    assert note["source"] == "rules" and "Customer cloud" in note["text"]


def test_reset_brings_the_sample_back():
    client.post("/api/customers/harrow/fix")
    client.post("/api/reset")
    assert client.get("/api/desk?customer=harrow").json()["customer"]["blocked"] == 8
    assert client.get("/health").status_code == 200


def blocked(desk):
    return client.get("/api/desk?customer=harrow", headers={"x-desk": desk}).json()["customer"]["blocked"]


def test_two_visitors_do_not_disturb_each_other():
    assert blocked("one") == blocked("two") == 8
    client.post("/api/customers/harrow/fix", headers={"x-desk": "one"})
    assert (blocked("one"), blocked("two")) == (0, 8)
    client.post("/api/reset", headers={"x-desk": "two"})
    assert blocked("one") == 0


def test_a_step_on_a_desk_the_server_no_longer_has_is_explained_and_not_done():
    blocked("lost")
    api.desks.clear()
    r = client.post("/api/customers/harrow/fix", headers={"x-desk": "lost"})
    assert r.status_code == 409 and "Monday morning" in r.json()["detail"]
    assert blocked("lost") == 8


def test_only_the_latest_desks_are_kept():
    for i in range(api.MAX_DESKS + 5):
        blocked(f"v{i}")
    assert len(api.desks) == api.MAX_DESKS


def test_answers_of_the_api_are_not_kept_by_a_cache():
    assert client.get("/api/desk").headers["cache-control"] == "private, no-store"


def test_a_mistyped_page_leads_back_to_the_app_and_a_wrong_api_call_is_told():
    page = client.get("/nope", headers={"accept": "text/html"}, follow_redirects=False)
    assert page.status_code == 307 and page.headers["location"] == "/"
    assert client.get("/nope").status_code == 404
