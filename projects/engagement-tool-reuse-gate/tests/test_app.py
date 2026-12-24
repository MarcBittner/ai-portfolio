import json

import httpx
import pytest
from fastapi.testclient import TestClient

from reusegate import main


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def stores(client):
    return next(w for w in client.get("/api/setup").json()["workflows"] if w["id"] == "stores")


def post(client, path, **body):
    r = client.post(f"/api/{path}", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_the_list_starts_with_the_tool_that_saves_most(client):
    got = client.get("/api/setup").json()
    assert [(w["id"], w["saves"]) for w in got["workflows"]] == [("stores", 120), ("interviews", 70), ("prices", 48)]
    assert len(got["market"]) == 123


def test_the_guided_path_from_blocked_to_ready(client, stores):
    text, sheet = stores["text"], stores["sheet"]
    first = post(client, "scan", text=text, sheet=sheet)
    kinds = [f["kind"] for f in first["findings"]]
    assert first["verdict"]["code"] == "blocked"
    assert {k: kinds.count(k) for k in set(kinds)} == {"name": 4, "number": 3, "derived": 1, "source": 1, "profile": 4}
    assert first["fits"] == 1

    text = post(client, "fix", text=text, sheet=sheet)["text"]
    assert "below {{ebitda_to_revenue}}" in text
    second = post(client, "scan", text=text, sheet=sheet)
    assert {f["kind"] for f in second["findings"]} == {"source", "profile"}

    text = post(client, "widen", text=text, sheet=sheet)["text"]
    third = post(client, "scan", text=text, sheet=sheet)
    assert third["fits"] >= 5
    source, = third["findings"]
    text = post(client, "fix", text=text, sheet=sheet, keys=[source["key"]])["text"]
    assert post(client, "scan", text=text, sheet=sheet)["verdict"]["code"] == "look"

    seen = post(client, "look", text=text, sheet=sheet)
    assert seen["reason"] == "No model is connected."
    hint, = seen["phrases"]
    assert hint["text"].startswith("the only chain")
    hints = [[hint["text"], hint["why"]]]
    assert post(client, "scan", text=text, sheet=sheet, hints=hints, read=True)["verdict"]["code"] == "blocked"

    text = text.replace("It is the only chain in its area with its own distribution center.\n", "")
    assert post(client, "scan", text=text, sheet=sheet, hints=hints, read=True)["verdict"]["code"] == "ask"
    done = post(client, "scan", text=text, sheet=sheet, hints=hints, read=True, approval="client partner, 3 March")
    assert done["verdict"]["code"] == "ready"

    other = post(client, "fill", text=text, sheet=sheet, values=stores["next"])
    assert (other["missing"], other["leaks"]) == ([], [])
    assert "Zennor Pet Supply" in other["text"]


def test_the_contract_beats_the_cleaning(client):
    w = next(w for w in client.get("/api/setup").json()["workflows"] if w["id"] == "interviews")
    assert post(client, "scan", text=w["text"], sheet=w["sheet"])["verdict"]["code"] == "never"


def test_the_price_tracker_hides_a_name_in_a_file_and_a_figure_in_a_rule(client):
    w = next(w for w in client.get("/api/setup").json()["workflows"] if w["id"] == "prices")
    got = post(client, "scan", text=w["text"], sheet=w["sheet"])["findings"]
    assert [(f["kind"], f["text"]) for f in got] == [
        ("name", "norvane-supply"), ("derived", "11.4%"), ("unused", "{{currency}}")]


def model(client, monkeypatch, answer):
    sent = []

    def handle(request):
        sent.append(json.loads(request.content)["messages"][1]["content"])
        return answer(request) if callable(answer) else httpx.Response(
            200, json={"model": "test-model", "choices": [{"message": {"content": answer}}]})
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    main.app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    return sent


def test_the_model_never_sees_a_name_a_figure_or_a_source(client, monkeypatch, stores):
    sent = model(client, monkeypatch, '{"phrases": []}')
    got = post(client, "look", text=stores["text"], sheet=stores["sheet"])
    assert got["source"] == "test-model"
    assert got["sent"] == sent[0]
    for secret in ("Quillmark", "quillmark", "Lantern", "Marrant", "412.6", "381", "18.2", "214k", "big box chain"):
        assert secret not in sent[0]


def test_a_phrase_the_model_made_up_is_dropped(client, monkeypatch, stores):
    model(client, monkeypatch, json.dumps({"phrases": [
        {"text": "the only chain in its area", "why": "unique"}, {"text": "founded by two brothers", "why": "x"},
        {"text": "Rank", "why": "too short"}]}))
    got = post(client, "look", text=stores["text"], sheet=stores["sheet"])
    assert got["phrases"] == [{"text": "the only chain in its area", "why": "unique"}]


def fail(_):
    raise httpx.ConnectError("gone")


@pytest.mark.parametrize("answer", [
    fail, lambda _: httpx.Response(500), lambda _: httpx.Response(200, text="no json"), "I see nothing.",
    '{"phrases": null}', '{"phrases": [1]}', lambda _: httpx.Response(200, json={"x_tier": "offline"}),
])
def test_a_model_that_fails_is_replaced_by_rules_and_says_so(client, monkeypatch, stores, answer):
    model(client, monkeypatch, answer)
    got = post(client, "look", text=stores["text"], sheet=stores["sheet"])
    assert got["source"] == ""
    assert got["reason"] == "The model gave no answer that could be used."
    assert got["phrases"][0]["text"].startswith("the only chain")


def test_model_calls_are_capped(client, monkeypatch, stores):
    sent = model(client, monkeypatch, '{"phrases": []}')
    monkeypatch.setattr(main, "CALLS_PER_HOUR", 1)
    answers = [post(client, "look", text=stores["text"], sheet=stores["sheet"]) for _ in range(2)]
    assert len(sent) == 1
    assert "for this hour" in answers[1]["reason"]


@pytest.mark.parametrize("body, says", [
    ({"text": "x"}, "engagement sheet"), ({"text": "x" * 20_001, "sheet": "client: A Co"}, "too long"),
    ({"text": "x", "sheet": "colour: red"}, "Line 1"),
])
def test_wrong_input_is_422_with_a_sentence(client, body, says):
    r = client.post("/api/scan", json=body)
    assert r.status_code == 422
    assert says in r.json()["error"]


def test_health(client):
    assert client.get("/health").status_code == 200


def test_a_body_that_would_fill_the_memory_is_refused(client):
    r = client.post("/api/scan", json={"text": "x" * 500_000, "sheet": "client: A Co"})
    assert r.status_code == 413
    assert "20,000" in r.json()["error"]


def test_the_sample_for_another_client_fits_the_description(client, stores):
    """The text still says pet retailer in the Pacific Northwest, so the next client has to be one."""
    company = next(c for c in client.get("/api/setup").json()["market"] if c["name"] == stores["next"]["client_name"])
    assert (company["sector"], company["region"]) == ("pet retail", "Pacific Northwest")
