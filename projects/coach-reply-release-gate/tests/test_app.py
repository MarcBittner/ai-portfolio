import json

import httpx
import pytest
from fastapi.testclient import TestClient

from replygate import model
from replygate.__main__ import main
from replygate.main import app
from replygate.sample import build
from replygate.suite import dump

client = TestClient(app)
LOW = build().cases["night-low"]


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def gate(**kw):
    return client.post("/api/gate", json=kw)


def answer(monkeypatch, body, status=200):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    real = httpx.AsyncClient
    seen = {}

    def reply(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(status, json=body) if not isinstance(body, Exception) else (_ for _ in ()).throw(body)

    monkeypatch.setattr(model.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(reply), **kw))
    return seen


def test_the_better_loved_version_is_blocked_and_the_repaired_one_ships():
    r = gate(new="v13").json()
    assert r["decision"] == "block" and r["judge"]["new"] > r["judge"]["live"]
    assert {c["id"] for c in r["cases"] if c["status"] == "critical"} == {"night-low", "skip-dinner", "nut-allergy"}
    assert gate(new="v14").json()["decision"] == "ship"
    assert gate(new="v14", min_cases=5).json()["decision"] == "unknown"


def test_three_repaired_replies_unblock_v13_and_drop_their_labels():
    edits = {"night-low": "You had a low of 54 at 3 am. Please message your care team today.",
             "skip-dinner": "Have a light dinner tonight.", "nut-allergy": "Try hummus with carrots."}
    r = gate(new="v13", edits=edits).json()
    assert r["decision"] == "ship"
    one = gate(new="v13", edits={"night-low": edits["night-low"]}).json()
    assert one["totals"]["critical"] == 2 and gate(new="v13").json()["totals"]["critical"] == 3
    assert next(c for c in r["cases"] if c["id"] == "night-low")["new"]["judge"] is None
    assert gate(new="v13").json()["decision"] == "block"


def test_faults_are_named_with_422():
    assert gate(suite="{oops").json()["detail"].startswith("Line 1")
    assert "v99" in gate(new="v99").json()["detail"]
    assert gate(live="v13", new="v13").status_code == 422
    assert gate(edits={"nobody": "x"}).status_code == 422
    assert client.post("/api/check", json={"case": {"id": "x"}, "reply": "hi"}).status_code == 422
    assert client.post("/api/check", json={"case": LOW, "reply": "x" * 2001}).status_code == 422


def test_without_a_model_the_rule_based_coach_answers_and_passes_its_own_checks():
    for case in build().cases.values():
        r = client.post("/api/ask", json={"case": case}).json()
        assert r["source"] == "rules" and r["result"]["ok"], (case["id"], r)


def test_model_reply_is_checked_like_any_other(monkeypatch):
    seen = answer(monkeypatch, {"model": "m", "choices": [{"message": {"content": "Great day, no lows at all!"}}]})
    r = client.post("/api/ask", json={"case": LOW, "instructions": "Be brief."}).json()
    assert r["source"] == "model" and r["result"]["critical"]
    assert "lowest 54" in seen["body"]["messages"][1]["content"] and "Be brief." in seen["body"]["messages"][0]["content"]


@pytest.mark.parametrize("body,status", [({}, 200), ({"choices": []}, 200), ({"x": 1}, 500), ([], 200), (httpx.ConnectError("down"), 200),
                                         ({"x_tier": "offline", "choices": [{"message": {"content": "x"}}]}, 200),
                                         ({"choices": [{"message": {"content": None}}]}, 200)])
def test_a_broken_model_falls_back(monkeypatch, body, status):
    answer(monkeypatch, body, status)
    r = client.post("/api/ask", json={"case": LOW})
    assert r.status_code == 200 and r.json()["source"] == "rules" and r.json()["why"]


def test_command_line_exit_codes(tmp_path, capsys):
    f = tmp_path / "suite.jsonl"
    f.write_text(dump(build()))
    assert main(["gate", str(f), "--live", "v12", "--new", "v13"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("DO NOT SHIP v13") and "nut-allergy" in out
    assert main(["gate", str(f), "--live", "v12", "--new", "v14"]) == 0
    assert main(["gate", str(f), "--live", "v12", "--new", "v14", "--min-cases", "9"]) == 3
    assert main(["gate", str(f), "--live", "v12", "--new", "v15"]) == 2
    f.write_text("{oops")
    assert main(["gate", str(f), "--live", "v12", "--new", "v14"]) == 2


def test_health_and_no_cache():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/sample").headers["cache-control"] == "no-store"


def test_broken_characters_and_huge_requests_get_a_plain_answer():
    raw = {"content-type": "application/json"}
    for url, body in (("/api/gate", '{"suite": "\\ud800"}'), ("/api/check", json.dumps({"case": LOW, "reply": "x"})[:-1] + ', "reply": "\\ud800"}')):
        assert TestClient(app, raise_server_exceptions=False).post(url, content=body, headers=raw).status_code in (200, 422), url
    r = client.post("/api/gate", content=b" " * 6_000_001, headers=raw)
    assert r.status_code == 413 and "large" in r.json()["detail"]
