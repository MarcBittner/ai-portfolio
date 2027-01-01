"""The whole path on the six folders. Needs Tesseract, as the app does."""

import shutil

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract is not installed")

ME = {"X-Visitor": "visitor-aaaaaaaa"}
OTHER = {"X-Visitor": "visitor-bbbbbbbb"}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    import os

    os.environ["CLAIM_DB"] = str(tmp_path_factory.mktemp("db") / "claims.db")
    os.environ.pop("LLM_GATEWAY_URL", None)
    from claimtrace.app import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean(client):
    for who in (ME, OTHER):
        client.post("/api/reset", headers=who)


def folder(client, name, who=ME):
    reply = client.get(f"/api/folders/{name}", headers=who)
    assert reply.status_code == 200
    return reply.json()


def set_fact(client, name, field, value, who=ME):
    return client.post(f"/api/folders/{name}/facts/{field}", json={"value": value}, headers=who)


@pytest.mark.parametrize("name,headline", [
    ("maple-court", "Likely owed: $1,450.00"),
    ("card-double", "Likely owed: $86.40"),
    ("birch-lane", "Nothing owed under these two rules"),
    ("card-late", "Too late for this rule: $0.00"),
    ("coffee-stain", "A person checks this first"),
    ("aspen-row", "Ask for receipts: $260.00 is in dispute"),
])
def test_each_folder_gets_its_answer_and_every_used_fact_has_a_place(client, name, headline):
    view = folder(client, name)
    assert view["claim"]["headline"] == headline
    assert view["source"] == "recorded answers of a Claude model"
    for fact in view["facts"]:
        if fact["state"] == "read":
            assert fact["page"] >= 1 and len(fact["box"]) == 4
    first = client.get(f"/api/folders/{name}/pages/1.jpg")
    assert first.status_code == 200 and first.content[:2] == b"\xff\xd8"


def test_a_stained_date_holds_the_letter_until_a_person_confirms_it(client):
    view = folder(client, "coffee-stain")
    assert view["queue"] == ["keys_returned"]
    assert client.get("/api/folders/coffee-stain/crop/keys_returned.jpg").content[:2] == b"\xff\xd8"
    refused = client.post("/api/folders/coffee-stain/letter", headers=ME)
    assert refused.status_code == 409 and "keys returned" in refused.json()["detail"]
    after = set_fact(client, "coffee-stain", "keys_returned", "2026-09-08").json()
    assert after["claim"]["headline"] == "Likely owed: $1,200.00"
    assert after["log"][0]["action"] == "confirmed" and after["log"][0]["by"] == "You"
    text = client.post("/api/folders/coffee-stain/letter", headers=ME).json()["text"]
    assert "September 8, 2026" in text and "$1,200.00" in text and "confirmed by a person" in text


def test_changing_a_date_changes_claim_sum_and_letter(client):
    assert "$1,450.00" in client.post("/api/folders/maple-court/letter", headers=ME).json()["text"]
    after = set_fact(client, "maple-court", "keys_returned", "2026-09-20").json()
    assert after["claim"]["status"] == "disputed" and after["claim"]["days"] == 15
    assert "Subject: Receipts for" in client.post("/api/folders/maple-court/letter", headers=ME).json()["text"]
    changed = set_fact(client, "maple-court", "receipts_attached", "yes").json()
    assert changed["claim"]["status"] == "nothing"
    assert client.post("/api/folders/maple-court/letter", headers=ME).status_code == 409


def test_two_visitors_do_not_see_each_other_and_reset_restores(client):
    set_fact(client, "maple-court", "list_sent", "2026-09-10")
    assert folder(client, "maple-court", OTHER)["claim"]["amount"] == 145_000
    assert folder(client, "maple-court")["claim"]["amount"] != 145_000
    assert client.post("/api/reset", headers=ME).status_code == 200
    again = folder(client, "maple-court")
    assert again["claim"]["amount"] == 145_000 and again["log"] == []


@pytest.mark.parametrize("field,value,code", [
    ("keys_returned", "2026-13-40", 422),
    ("keys_returned", "soon", 422),
    ("deposit_paid", "-5", 422),
    ("deposit_paid", "9" * 40, 422),
    ("receipts_attached", "maybe", 422),
    ("statement_sent", "2026-01-01", 404),
])
def test_bad_values_are_refused_and_change_nothing(client, field, value, code):
    assert set_fact(client, "maple-court", field, value).status_code == code
    assert folder(client, "maple-court")["log"] == []


def test_unknown_things_are_404_and_a_change_needs_a_visitor(client):
    for path in ("/api/folders/none", "/api/folders/maple-court/pages/9.jpg",
                 "/api/folders/maple-court/crop/nothing.jpg"):
        assert client.get(path, headers=ME).status_code == 404
    assert client.post("/api/folders/maple-court/facts/refunded", json={"value": "1"}).status_code == 400
    assert client.get("/health").json() == {"ok": True}


def test_a_dead_gateway_falls_back_to_the_recorded_answer(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    view = folder(client, "maple-court")
    assert view["source"] == "recorded answers of a Claude model" and view["claim"]["amount"] == 145_000
