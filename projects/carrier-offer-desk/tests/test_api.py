import pytest
from fastapi.testclient import TestClient

from offerdesk import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def start():
    return client.get("/api/sample").json()


def test_health():
    assert client.get("/health").status_code == 200


def test_two_visitors_do_not_see_each_other():
    a, b = start(), start()
    a = client.post("/api/send", json={"state": a["state"], "offer": 2000}).json()
    b2 = client.post("/api/desk", json=b["state"]).json()
    assert len(a["state"]["replies"]) == len(b2["state"]["replies"]) + 1 and b2["desk"] == b["desk"]


def test_own_reply_and_correction():
    s = start()["state"]
    r = client.post("/api/read", json={"state": s, "offer": 2100, "text": "need 2,700 all in",
                                       "carrier": {"name": "Mine", "authority_days": 500, "cargo_cover": 100000}})
    got = r.json()["state"]["replies"][-1]["reading"]
    assert (got["kind"], got["amount"]) == ("ask", 2700)


@pytest.mark.parametrize("change,says", [
    ({"log": "2050 yes\nrubbish"}, "Line 2"),
    ({"log": "2050 yes"}, "at least"),
])
def test_bad_log_is_explained(change, says):
    r = client.post("/api/desk", json={**start()["state"], **change})
    assert r.status_code == 422 and says in r.json()["detail"]


def test_bad_fields_are_explained_in_one_sentence():
    s = start()["state"]
    s["load"]["miss_cost"] = -5
    r = client.post("/api/desk", json=s)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str) and "missed" in r.json()["detail"].lower()


def test_an_ask_cannot_be_settled_without_an_amount():
    s = start()["state"]
    s["replies"][0]["settled"] = {"kind": "ask", "amount": None}
    r = client.post("/api/desk", json=s)
    assert r.status_code == 422 and "amount" in r.json()["detail"].lower()


def test_huge_body_is_refused():
    assert client.post("/api/desk", content=b"x" * 200_000).status_code == 413


def test_calling_list_runs_out():
    s = start()["state"]
    s["load"]["cover_by"] = 13 * 60 + 59
    s["load"]["minutes_per_call"] = 5
    for _ in range(30):
        r = client.post("/api/send", json={"state": s, "offer": 1300})
        if r.status_code != 200:
            break
        s = r.json()["state"]
    assert r.status_code == 409 and "Paste" in r.json()["detail"]


def test_replay_endpoint():
    r = client.post("/api/replay", json={"state": start()["state"], "settings": {"loads": 50}})
    assert r.status_code == 200 and len(r.json()["parts"]) == 4


def test_a_missed_pickup_cheaper_than_any_offer_is_explained():
    s = start()["state"]
    s["load"]["miss_cost"] = 100
    for path, body in (("/api/desk", s), ("/api/replay", {"state": s, "settings": {"loads": 50}})):
        r = client.post(path, json=body)
        assert r.status_code == 422 and "missed pickup" in r.json()["detail"]


def test_a_full_replay_queue_says_so_at_once(monkeypatch):
    monkeypatch.setattr(main, "_queue", main.threading.BoundedSemaphore(1))
    main._queue.acquire()
    r = client.post("/api/replay", json={"state": start()["state"], "settings": {"loads": 50}})
    assert r.status_code == 503 and "again" in r.json()["detail"]


def test_answers_are_not_kept_by_a_cache_on_the_way():
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
