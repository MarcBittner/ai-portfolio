import datetime as dt
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from releaseplan import note
from releaseplan.main import app
from releaseplan.sample import sample

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def body(**kw):
    return json.loads(sample(dt.date(2026, 1, 7)).model_dump_json()) | kw


def kinds(r):
    return {d["id"]: d["kind"] for d in r.json()["result"]["decisions"]}


def test_the_sample_starts_on_a_monday_and_uses_four_ways_out():
    assert body()["week_of"] == "2026-01-05"
    r = client.post("/api/plan", json=body())
    assert kinds(r) == {"recipe-card": "patch", "currency": "keep", "pickup": "patch", "slot": "wait",
                        "allergy": "ship"}
    # 12,900 + 1,900 + 16,300 + 6,200 + 2,200 = 39,500 of 240,000
    assert r.json()["result"]["as_asked"]["broken_pct_peak"] == pytest.approx(100 * 39_500 / 240_000)
    assert round(r.json()["result"]["broken_pct_peak"], 1) == 2.9


def test_two_mobile_days_fewer_hold_the_recipe_card_back():
    p = body()
    p["free_days"]["mobile"] = 2
    assert kinds(client.post("/api/plan", json=p))["recipe-card"] == "wait"


def test_a_stalled_patch_holds_the_server_change_and_a_good_one_releases_it():
    p = body()
    for c, k in zip(p["changes"], ("patch", "keep", "patch", "wait", "ship"), strict=True):
        c["locked"] = k
    p["changes"][0] |= {"locked": None, "patched_pct": 45}
    assert kinds(client.post("/api/plan", json=p))["recipe-card"] == "wait"
    p["changes"][0]["patched_pct"] = 92
    assert kinds(client.post("/api/plan", json=p))["recipe-card"] == "ship"


def test_wrong_input_is_answered_in_words():
    p = body()
    p["free_days"]["mobile"] = -1
    r = client.post("/api/plan", json=p)
    assert r.status_code == 422 and r.json()["error"].startswith("free days > mobile")
    p = body()
    p["builds"][0]["reads"]["GET /x"] = {"a": "numbr"}
    assert "numbr" in client.post("/api/plan", json=p).json()["error"]
    p = body()
    p["changes"][1]["id"] = p["changes"][0]["id"]
    assert "Two entries" in client.post("/api/plan", json=p).json()["error"]
    assert client.post("/api/plan", content="{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/plan", json=body(weeks=99)).status_code == 422
    assert client.post("/api/plan", content="x" * 400_001).status_code == 413


def test_no_changes_is_a_plan_too():
    r = client.post("/api/plan", json=body(changes=[])).json()["result"]
    assert r["decisions"] == [] and r["score"] == 0


TABLE = "\n".join(["version,a,b"] + [f"{b.name},{b.users[-2]},{b.users[-1]}" for b in sample().builds])


def test_a_pasted_table_replaces_the_users():
    r = client.post("/api/usage", json={"plan": body(), "text": TABLE.replace(",", "\t")})
    assert r.json()["plan"]["builds"][1]["users"] == [17_600, 12_900]


@pytest.mark.parametrize(("text", "says"), [
    ("", "empty"), ("version,a,b", "no app version under it"), (TABLE + "\nWindows 1.0,1,2", "Windows 1.0"),
    (TABLE.replace("12900", "many"), "many"), (TABLE.rsplit("\n", 1)[0], "No line for Android 5.8"),
    (TABLE + "\nAndroid 5.8,1,2", "twice"), (TABLE + ",5", "more weeks"),
])
def test_a_wrong_table_says_what_is_wrong(text, says):
    r = client.post("/api/usage", json={"plan": body(), "text": text})
    assert r.status_code == 422 and says in r.json()["error"]


def test_the_note_without_a_model():
    r = client.post("/api/note", json=body()).json()
    assert r["source"] == "rules" and "No model" in r["why"]
    assert "Remove the old delivery slot field: waits until 12 January." in r["text"]


def model_says(monkeypatch, reasons):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    answer = {"choices": [{"message": {"content": json.dumps({"reasons": reasons})}}]}
    monkeypatch.setattr(httpx, "post", lambda url, **kw: httpx.Response(200, json=answer,
                                                                        request=httpx.Request("POST", url)))


def test_model_sentences_are_checked_one_by_one(monkeypatch):
    model_says(monkeypatch, {
        "recipe-card": "Old apps crash on the new card, and 16.5% of app users still run them.",
        "currency": "Only 7% of users would notice.",
        "pickup": "We decided to delay this one.",
        "slot": "It goes out this week because it is easy.",
    })
    r = client.post("/api/note", json=body()).json()
    assert r["source"] == "model" and "Old apps crash on the new card" in r["text"]
    assert "7% of users" not in r["text"] and "delay this one" not in r["text"] and "easy" not in r["text"]
    assert len(r["refused"]) == 4


def test_a_dead_model_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/note", json=body()).json()
    assert r["source"] == "rules" and "usable" in r["why"]
    model_says(monkeypatch, {})
    assert client.post("/api/note", json=body()).json()["source"] == "rules"


def test_calls_to_the_model_are_capped(monkeypatch):
    monkeypatch.setattr(note, "DAILY_CALLS", 0)
    model_says(monkeypatch, {"recipe-card": "Fine."})
    assert "used up" in client.post("/api/note", json=body()).json()["why"]


def test_a_change_to_an_endpoint_no_version_lists_is_not_called_safe():
    p = body()
    p["changes"][1]["endpoint"] = "GET /subscriptions"
    d = client.post("/api/plan", json=p).json()["result"]["decisions"][1]
    assert d["breaks"] == [] and "No app version lists GET /subscriptions" in d["unchecked"]
    text = client.post("/api/note", json=p).json()["text"]
    assert "nothing was checked" in text
    p = body()
    p["changes"][0]["after"] = {"blocks": []}
    assert "empty list" in client.post("/api/plan", json=p).json()["result"]["decisions"][0]["unchecked"]
    assert all(d["unchecked"] == "" for d in client.post("/api/plan", json=body()).json()["result"]["decisions"])


@pytest.mark.parametrize(("old", "new"), [
    ('"2026-01-05"', '"9999-12-31"'), ("Try this one.", "\\ud800"), ('"minutes": 25', '"minutes": ' + "[" * 300 + "]" * 300),
    ('"minutes": 25', '"minutes": ' + "[" * 9000 + "]" * 9000), ('"minutes": 25', '"minutes": ' + "9" * 5000),
    ('"mobile"', '"\\ud800"'),
])
def test_odd_input_never_ends_in_a_raw_error(old, new):
    raw = json.dumps(body())
    assert old in raw
    r = TestClient(app, raise_server_exceptions=False).post(
        "/api/plan", content=raw.replace(old, new), headers={"content-type": "application/json"})
    assert 400 <= r.status_code < 500 and r.json()["error"]


def test_a_table_that_is_no_table_is_answered_in_words():
    for text in ('a\x00,1,2\n\r\r"x', '"' + "a" * 19_000, "a\rb,1", ",,,\n,"):
        r = TestClient(app, raise_server_exceptions=False).post("/api/usage", json={"plan": body(), "text": text})
        assert r.status_code == 422 and r.json()["error"], text[:9]


def test_an_answer_may_not_be_stored_by_a_cache():
    assert client.get("/api/sample").headers["cache-control"] == "no-store"
