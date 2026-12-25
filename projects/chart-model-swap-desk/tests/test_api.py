import pytest
from fastapi.testclient import TestClient

from swapdesk.main import app

client = TestClient(app)


def post(path, body, status=200):
    r = client.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


@pytest.fixture
def desk():
    return client.get("/api/sample").json()


def test_health():
    assert client.get("/health").status_code == 200


def test_the_guided_path(desk):
    home = desk["questions"][0]
    first = post("/api/review", desk)["questions"][0]
    note = next(c for c in home["cases"] if c["id"] == first["next"])
    note["answer"] = "no"
    desk["questions"] = [post("/api/fill", {"question": q, "settings": desk["settings"]}) for q in desk["questions"]]
    r = post("/api/review", desk)
    assert [q["verdict"] for q in r["questions"]] == ["keep", "switch", "open"]
    assert [(q["read"], q["disagreements"]) for q in r["questions"]] == [(18, 20), (11, 22), (10, 14)]
    assert (r["questions"][0]["harm_new"], r["questions"][0]["harm_old"]) == (7, 1)
    assert "4 in 100" in r["questions"][0]["why"]  # 9 / 256 = 3.5%
    word = r["questions"][0]["words"][0]
    assert (word["word"], word["misses"], word["of_misses"]) == ("planned", 7, 7)
    assert r["saves"] == 3400


def test_a_wider_limit_can_open_a_verdict_again(desk):
    fill = lambda: [post("/api/fill", {"question": q, "settings": desk["settings"]}) for q in desk["questions"]]  # noqa: E731
    desk["questions"] = fill()
    desk["settings"] |= {"limit": 20, "limit_moved": True}
    r = post("/api/review", desk)
    # The unread charts could now change the first verdict, so it is taken back until they are read.
    assert [q["verdict"] for q in r["questions"]] == [None, "switch", "switch"]
    assert "limit was changed after charts had been read" in r["memo"]
    desk["questions"] = fill()
    assert [q["verdict"] for q in post("/api/review", desk)["questions"]] == ["keep", "switch", "switch"]


def test_two_visitors_do_not_see_each_other(desk):
    desk["questions"][0]["cases"][0]["answer"] = "yes"
    assert post("/api/review", desk)["read"] == 1
    assert post("/api/review", client.get("/api/sample").json())["read"] == 0


def test_marks_come_from_the_word_list_without_a_model(desk, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    q = desk["questions"][0]
    r = post("/api/mark", {"text": q["cases"][0]["text"], "ask": q["ask"], "rule": q["rule"], "words": q["words"]})
    assert r["by"] == "words" and r["spans"]


def test_wrong_input_is_refused_in_words(desk):
    bad = {**desk, "settings": {**desk["settings"], "limit": 0}}
    assert post("/api/review", bad, 422)["error"] == "Harmful misses you accept must be at least 0.5."
    assert client.post("/api/review", content="{").json()["error"] == "The request could not be read."
    assert client.post("/api/review", content="x" * 3_000_001).status_code == 413
    assert "no column" in post("/api/from-table", {"table": "a,b\n1,2"}, 422)["error"]


def test_the_example_table_can_be_read():
    d = post("/api/from-table", {"table": client.get("/api/example").json()["table"]})
    assert (d["questions"][0]["charts"], len(d["questions"][0]["cases"])) == (4, 2)


def test_a_new_table_starts_with_an_untouched_limit(desk):
    settings = desk["settings"] | {"limit": 20, "limit_moved": True}
    table = client.get("/api/example").json()["table"]
    got = client.post("/api/from-table", json={"table": table, "settings": settings}).json()["settings"]
    assert (got["limit"], got["limit_moved"]) == (20, False)


def test_a_mistyped_address_leads_back_to_the_page():
    r = client.get("/nope", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (307, "/")
    assert client.get("/api/nope").status_code == 404
