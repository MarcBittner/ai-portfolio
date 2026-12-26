import json

import httpx
import pytest
from fastapi.testclient import TestClient

from injurybench import note
from injurybench.case import SAMPLE, SAMPLE_NOTE
from injurybench.main import app

client = TestClient(app)
CASE = SAMPLE.model_dump(mode="json")
IN_USE = {"unclear": "again", "restart": "log", "facts": "once", "approval": "case"}
SAFE = {"unclear": "look", "restart": "log", "facts": "each", "approval": "letter"}


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def read(text):
    return client.post("/api/read", json={"case": CASE, "note": text}).json()


def got(r):
    out = [dict(c["change"]) for c in r["changes"]]
    for c in out:
        if c["type"] == "new_provider":
            c["name"] = c.pop("provider")["name"]
    return out


def answer(monkeypatch, content, status=200):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    seen = []

    def handler(req):
        seen.append(json.loads(req.content))
        return httpx.Response(status, json={"choices": [{"message": {"content": content}}], "model": "tiny"})

    monkeypatch.setattr(note, "TRANSPORT", httpx.MockTransport(handler))
    return seen


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_guided_path():
    def wrong(**settings):
        return client.post("/api/bench", json={"case": CASE, "test": {**IN_USE, **settings}, "notes": []}).json()["test"]["wrong"]
    assert wrong() == 24
    assert wrong(facts="each") == 9
    assert wrong(facts="each", approval="letter") == 6
    assert wrong(**SAFE) == 0


def test_note_becomes_a_test_that_the_version_in_use_fails():
    r = read(SAMPLE_NOTE)
    assert got(r) == [{"type": "accident_date", "date": "2026-03-03"}, {"type": "new_provider", "name": "Bayview Imaging"}]
    scenario = {"moment": "approval", "changes": [c["change"] for c in r["changes"]], "title": SAMPLE_NOTE}
    b = client.post("/api/bench", json={"case": CASE, "test": SAFE, "notes": [scenario]}).json()
    assert (b["notes"][0]["in_use"], b["notes"][0]["test"], b["release"]) == ("wrong", "right", True)
    both = client.post("/api/run", json={"case": CASE, "test": SAFE, "scenario": scenario}).json()
    assert both["in_use"]["letter"]["total"] == 1100 and both["test"]["letter"]["total"] == 8370


@pytest.mark.parametrize("text, expect", [
    ("The crash was 3/3/2026.", [{"type": "accident_date", "date": "2026-03-03"}]),
    ("Accident happened not on March 13 but on March 3.", [{"type": "accident_date", "date": "2026-03-03"}]),
    ("Accident was on March 13.", []),  # what the case already says
    ("Accident was on February 31.", []),
    ("Client called, asked how long this takes.", []),
    ("Harbor Orthopedics sent a corrected bill, the April visit is $610.", [{"type": "bill", "provider": "Harbor Orthopedics", "amount": 610}]),
    ("She found another lawyer and wants us to stop.", [{"type": "withdrawn"}]),
    ("She is still going to Harbor Orthopedics.", []),
    ("The Riverside Physical Therapy bill is missing.", [{"type": "new_provider", "name": "Riverside Physical Therapy"}]),
    ("She saw Riverside Physical Therapy twice.", [{"type": "new_provider", "name": "Riverside Physical Therapy"}]),
])
def test_reading_without_a_model(text, expect):
    r = read(text)
    assert got(r) == expect and r["by"] == "rules"


def test_code_refuses_what_the_note_does_not_say(monkeypatch):
    seen = answer(monkeypatch, json.dumps({"changes": [
        {"type": "accident_date", "date": "2026-03-03", "quote": "The accident was on March 3, not March 13"},
        {"type": "accident_date", "date": "2026-03-13", "quote": "The accident was on March 3, not March 13"},
        {"type": "new_provider", "name": "Bayview Imaging", "channel": "fax", "quote": "She also had an MRI at Bayview Imaging"},
        {"type": "new_provider", "name": "Summit Radiology", "quote": "She also had an MRI at Bayview Imaging"},
        {"type": "bill", "provider": "Harbor Orthopedics", "amount": 99, "quote": "Harbor corrected its bill"},
        {"type": "withdrawn", "quote": "Client called back."},
        "nonsense",
    ]}))
    r = read(SAMPLE_NOTE)
    assert r["by"] == "model" and len(r["refused"]) == 5
    assert got(r) == [{"type": "accident_date", "date": "2026-03-03"}, {"type": "new_provider", "name": "Bayview Imaging"}]
    assert "visits" not in json.dumps(seen[0]) and "Dana" not in json.dumps(seen[0])


@pytest.mark.parametrize("content, status", [("no json", 200), ("[]", 200), ('{"changes": 4}', 200), ("{}", 500), (None, 200)])
def test_a_broken_model_leaves_the_rules(monkeypatch, content, status):
    answer(monkeypatch, content, status)
    r = read(SAMPLE_NOTE)
    assert r["by"] == "rules" and len(r["changes"]) == 2 and r["why"]


def test_dead_gateway(monkeypatch):
    monkeypatch.setattr(note, "TRANSPORT", None)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in read(SAMPLE_NOTE)["why"]


@pytest.mark.parametrize("edit, says", [
    ({"accident": "2026-02-31"}, "accident"),
    ({"providers": []}, "providers"),
    ({"providers": [CASE["providers"][0], CASE["providers"][0]]}, "twice"),
    ({"corrected_bill": -4}, "corrected_bill"),
    ({"client": ""}, "client"),
])
def test_a_wrong_case_gets_a_sentence(edit, says):
    r = client.post("/api/bench", json={"case": {**CASE, **edit}, "test": SAFE, "notes": []})
    assert r.status_code == 422 and says in r.json()["error"]


def test_a_moment_the_case_does_not_have_is_refused():
    r = client.post("/api/run", json={"case": CASE, "test": SAFE, "scenario": {"kind": "withdrawn", "moment": "ask:9"}})
    assert r.status_code == 422 and "step" in r.json()["error"]


def test_huge_and_nan_bodies():
    assert client.post("/api/bench", content=b"x" * 400_000).status_code == 413
    raw = json.dumps({"case": CASE, "test": SAFE, "notes": []}).replace('"corrected_bill": 610.0', '"corrected_bill": NaN')
    assert client.post("/api/bench", content=raw, headers={"content-type": "application/json"}).status_code == 422
