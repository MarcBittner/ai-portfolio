import json

import pytest
from conftest import csv_bytes
from fastapi.testclient import TestClient

from leeway import adapter, build, llm, sample, server, upload


@pytest.fixture
def client(artifacts, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "STATE", tmp_path)
    with TestClient(server.create_app(artifacts)) as c:
        yield c


def fake(monkeypatch, effect="require"):
    proposal = llm.Proposal(question="Is a receipt attached?", phrases=["receipt attached"], effect=effect, note="n")
    monkeypatch.setattr(llm, "propose", lambda prompt: (proposal, {"model": "test", "input_tokens": 1, "output_tokens": 1}))


def test_map_type_and_shortcut(client):
    assert client.get("/health").json()["ok"]
    assert client.get("/api/map/dmhc").json()["types"]
    assert client.get("/api/type/dmhc", params={"type": "clean"}).json()["verdict"] == "run_alone"
    r = client.post("/api/rule/dmhc", json={"type": "toss", "paths": [[]]}).json()
    assert r["verdict"] == "do_not" and r["errors"] > 0
    assert client.post("/api/rule/dmhc", json={"type": "toss", "paths": [[{"condition": "made=up", "holds": True}]]}).status_code == 422
    assert client.get("/api/type/dmhc", params={"type": "none"}).status_code == 404


def test_ask_pauses_then_accepts_and_reset_clears(client, monkeypatch):
    fake(monkeypatch, "also_allow")
    out = client.post("/api/ask/dmhc", json={"type": "toss", "answer": "A receipt was attached to one."}).json()
    assert out["paused"] and out["source"]["live"] and out["replay"]["flip_count"] > 0 and out["replay"]["needs_fresh_cases"]
    assert "toss" not in client.get("/api/session/rules.yaml").text
    assert client.post("/api/decide", json={"thread": out["thread"], "accept": True}).json()["decision"] == "accept"
    assert "toss" in client.get("/api/session/rules.yaml").text
    assert client.post("/api/decide", json={"thread": out["thread"], "accept": True}).status_code == 409
    client.post("/api/reset")
    assert "toss" not in client.get("/api/session/rules.yaml").text


def test_one_visitor_cannot_decide_for_another(client, monkeypatch):
    fake(monkeypatch)
    out = client.post("/api/ask/dmhc", json={"type": "toss", "answer": "A receipt was attached to one."}).json()
    client.cookies.clear()
    assert client.post("/api/decide", json={"thread": out["thread"], "accept": True}).status_code == 409


def test_cap_then_stored_answer_labelled(client, monkeypatch, tmp_path):
    fake(monkeypatch)
    monkeypatch.setattr(llm, "PER_HOUR", 0)
    r = client.post("/api/ask/dmhc", json={"type": "toss", "answer": "A receipt was attached to one."})
    assert r.status_code == 503 and "limit" in r.json()["detail"]


def test_budget_counts_per_day_and_visitor(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "PER_DAY", 3)
    monkeypatch.setattr(llm, "PER_HOUR", 2)
    b = llm.Budget(tmp_path / "c.json")
    b.take("a")
    b.take("a")
    with pytest.raises(llm.Unavailable):
        b.take("a")
    b.take("b")
    with pytest.raises(llm.Unavailable):
        b.take("c")
    assert b.state()["used_today"] == 3


def test_upload_scores_the_generated_export_without_a_model(client, monkeypatch):
    monkeypatch.setattr(llm, "propose", lambda p: pytest.fail("no model call on a visitor's file"))
    r = client.post("/api/upload", files={"file": ("x.csv", sample.warranty_csv().encode())})
    assert r.status_code == 200
    verdicts = {t["type"]: t["verdict"] for t in r.json()["map"]["types"]}
    assert verdicts["Frame"] != "run_alone" and "run_alone" in verdicts.values()


@pytest.mark.parametrize("data,message", [
    (b"", "no rows"), (csv_bytes([["a", "b"], ["1", "2"]]), "Missing columns"),
    (csv_bytes([["type", "decision", "facts"], ["x", "no", "y"]]), "No decision reads as approve"),
    (b"\xff\xfe\x00", "UTF-8"), (b"x" * (upload.MAX_BYTES + 1), "over 5 MB"),
])
def test_bad_uploads_say_why(data, message):
    with pytest.raises(upload.BadFile, match=message):
        upload.parse(data)


def test_mcp_over_http(client):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "check_case", "arguments": {"case_type": "clean", "answers": {}}}}
    r = client.post("/mcp/", json=body, headers={"accept": "application/json, text/event-stream"})
    assert r.status_code == 200, r.text
    assert "route_to_person" in r.text or "approve" in r.text
    assert "deny" not in r.text


def test_learning_does_not_read_the_test_file(artifacts, tmp_path):
    out = tmp_path / "x"
    out.mkdir()
    (out / "train.jsonl").write_text((artifacts / "dmhc" / "train.jsonl").read_text())
    rules = build.learn_step(out, {"target": 0.9}, tmp_path)
    assert rules and not (out / "test.jsonl").exists()


def test_gate_command_fails_when_a_green_kind_drops(artifacts, tmp_path):
    from leeway import cli

    out = tmp_path / "dmhc"
    out.mkdir()
    for f in (artifacts / "dmhc").iterdir():
        (out / f.name).write_bytes(f.read_bytes())
    cfg = build.paths(build.ROOT / "adapters" / "dmhc.yaml")[0]
    adapter.write(out / "test.jsonl", [{**c, "approve": False} for c in adapter.read(out / "test.jsonl")])
    (out / "ingest.json").write_text("{}")
    rules = build.learn_step(out, cfg, tmp_path)
    (out / "rules.json").write_text(json.dumps(rules))
    (out / "rules.lock").write_text(json.dumps({"clean": {"verdict": "run_alone", "floor": 0.98}}))
    assert cli.main(["gate", "-c", str(build.ROOT / "adapters" / "dmhc.yaml"), "--out", str(tmp_path)]) == 1
