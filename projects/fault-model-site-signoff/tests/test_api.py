import httpx
import pytest
from fastapi.testclient import TestClient

from signoff import main, note
from signoff.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def ask(**q):
    r = client.post("/api/judge", json=q)
    assert r.status_code == 200, r.text
    return r.json()


def site(out, name):
    return next(s for s in out["sites"] if s["site"] == name)


def test_the_first_screen_proves_nothing_yet():
    out = ask()
    assert not [s for s in out["sites"] if s["verdict"] == "go_live"]
    assert out["sample"]["claim"]["pct"] > 90


def test_a_visitors_settings_do_not_reach_the_next_visitor():
    before = ask(split="lots", build="rc3")
    moved = {"Northfield": {"level": 0.9, "false_stop_cost": 1, "missed_wafer_cost": 1}}
    assert site(ask(split="lots", build="rc3", settings=moved), "Northfield")["verdict"] != "go_live"
    assert ask(split="lots", build="rc3") == before


def test_the_sample_file_can_be_sent_back_and_is_not_cached():
    r = client.get("/api/sample-file", params={"split": "lots", "build": "rc1"})
    assert r.headers["cache-control"] == "private, no-store"
    out = ask(csv=r.text)
    assert site(out, "Lindmoor")["blocked_by"] == "same_answer" and out["sample"] is None


def test_wrong_input_gets_one_plain_sentence():
    r = client.post("/api/judge", json={"csv": "hello"})
    assert r.status_code == 422 and "Missing columns" in r.json()["detail"]
    r = client.post("/api/judge", json={"settings": {"Northfield": {"level": 7, "false_stop_cost": 1, "missed_wafer_cost": 1}}})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert client.post("/api/judge", content=b"{" + b" " * 4_100_000).status_code == 413
    assert client.get("/api/wafer/none").status_code == 404


def differing(build):
    return site(ask(split="lots", build=build), "Lindmoor")["disagree_runs"][0]["run"]


def test_a_differing_wafer_can_be_opened_and_its_trace_sent_back():
    run = differing("rc1")
    w = client.get(f"/api/wafer/{run}", params={"split": "lots", "build": "rc1"}).json()
    assert (w["notebook_score"] >= 0.5) != (w["product_score"] >= 0.5)
    assert any(v is None for v in w["values"][0])
    body = {"chamber": w["chamber"], "split": "lots", "build": "rc1", "values": w["values"]}
    assert client.post("/api/trace", json=body).json()["product_score"] == w["product_score"]
    fixed = client.post("/api/trace", json=body | {"build": "rc3"}).json()
    assert fixed["product_score"] == fixed["notebook_score"]


def test_a_trace_that_cannot_be_scored_is_refused():
    good = [[1.0] * 20] * 4
    for values, says in (([[1.0] * 19] * 4, "20 places"), ([[None] * 7 + [1.0] * 13] * 4, "first 7"), ([[1e9] * 20] * 4, "")):
        r = client.post("/api/trace", json={"chamber": "LM-1", "values": values})
        assert r.status_code == 422 and says in r.json()["detail"]
    assert client.post("/api/trace", json={"chamber": "no", "values": good}).status_code == 404


def test_without_a_model_the_rules_write_the_note_and_say_so():
    r = client.post("/api/note", json={"site": "Lindmoor", "split": "lots", "build": "rc1"}).json()
    assert r["written_by"] == "rules" and r["orders"][0].startswith("HOLD") and "connected" in r["why_rules"]


def test_a_dead_model_address_still_gives_a_note(monkeypatch):
    for dead in ("http://127.0.0.1:9", "not an address"):
        monkeypatch.setenv("LLM_GATEWAY_URL", dead)
        r = client.post("/api/note", json={"site": "Northfield", "split": "lots", "build": "rc1"})
        assert r.status_code == 200 and r.json()["why_rules"] == "The language model did not answer."


NF = {"split": "lots", "build": "rc1"}


@pytest.mark.parametrize("text, why", [
    ("Please go live. The model let 8 faulty wafers through, the limits 27.", ""),
    ("Please go live. The model let 9 faulty wafers through.", "9"),
    ("Please go live, it is ten times better.", '"ten"'),
    ("The site looks fine.", "did not state"),
    ("Do not go live.", "turned the decision around"),
    ("Go live, or run beside for a while.", '"run beside"'),
    ("Go live as at Lindmoor.", "another site"),
    ("go live " * 50, "too long"),
    ("", "empty"),
])
def test_model_text_is_checked_against_the_facts(text, why):
    s = site(ask(**NF), "Northfield")
    out = note.write(s, ["Northfield", "Lindmoor"], 3, chat=lambda *a: text)
    assert (out["written_by"] == "model") == (why == "") and why in out["why_rules"]
    assert out["orders"][0].startswith("GO LIVE")


def test_the_rules_text_passes_the_check_made_for_the_model():
    for build in ("rc1", "rc3"):
        for split in ("wafers", "lots"):
            for s in ask(split=split, build=build)["sites"]:
                assert note.problem(note.explanation(s), s, []) == ""


def test_a_model_answer_without_text_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid/v1")
    sent = {}

    def post(url, **kw):
        sent.update(url=url, **kw)
        return httpx.Response(200, json={"choices": []}, request=httpx.Request("POST", url))

    monkeypatch.setattr(note.httpx, "post", post)
    r = client.post("/api/note", json={"site": "Northfield", **NF}).json()
    assert r["written_by"] == "rules" and sent["url"] == "http://model.invalid/v1/chat/completions"
    assert sent["json"]["model"]


def test_health_does_not_wait_for_training(monkeypatch):
    monkeypatch.setattr(main.release, "train", lambda *_: 1 / 0)
    assert client.get("/health").json() == {"status": "ok"}
