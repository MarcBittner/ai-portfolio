import pytest
from fastapi.testclient import TestClient

from exportrecon import __main__ as cli
from exportrecon import api, llm, mapping, narrate, pipeline, samples
from exportrecon.evaluate import evaluate


def run(**kw):
    d = samples.make(**kw)
    return pipeline.run(d["blotter"], d["broker"]), d


def test_finds_exactly_the_injected_breaks():
    report, data = run(seed=3)
    assert report["status"] == "breaks"
    assert report["parity"] is True
    for kind, ids in data["truth"].items():
        assert sorted(b["trade_id"] for b in report["breaks"] if b["kind"] == kind) == ids


def test_drifted_export_is_blocked():
    report, _ = run(seed=3, drift=True)
    assert report["status"] == "blocked"
    assert any("trade_date" in f for f in report["failures"])
    assert report["breaks"] == []


def test_eval_gate_passes():
    assert evaluate()["passed"]


def test_bad_model_fields_are_rejected_and_replaced(monkeypatch):
    reply = ("trade_id=Exec Ref|digits\ntrade_date=TradeDt|date_iso\nsymbol=Ticker|symbol\n"
             "side=B/S|side\nquantity=Shares|rm -rf\nprice=Px (USD)|number")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": reply, "tier": "free",
                                                      "label": "", "model": "m"})
    header, rows = pipeline.read_csv(samples.make()["broker"], "broker")
    out = mapping.propose(header, rows, use_model=True)
    assert {r["field"] for r in out["rejected"]} == {"trade_date", "symbol", "quantity"}
    assert all(c["ok"] for c in out["checks"])


def test_model_down_falls_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    header, rows = pipeline.read_csv(samples.make()["broker"], "broker")
    out = mapping.propose(header, rows, use_model=True)
    assert out["source"] == "name heuristic" and "unavailable" in out["note"]


def test_summary_with_invented_numbers_is_rejected(monkeypatch):
    report, _ = run()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "Found 9999 breaks.",
                                                      "tier": "free", "label": "", "model": "m"})
    out = narrate.narrate(report, use_model=True)
    assert out["source"] == "template" and "9999" in out["note"]


def test_input_limits():
    with pytest.raises(pipeline.BadInput):
        pipeline.read_csv("only_header", "x")


def test_cli_exit_codes(tmp_path, capsys):
    for drift, code in ((False, 1), (True, 2)):
        d = samples.make(drift=drift)
        (tmp_path / "a.csv").write_text(d["blotter"])
        (tmp_path / "b.csv").write_text(d["broker"])
        assert cli.main([str(tmp_path / "a.csv"), str(tmp_path / "b.csv")]) == code
    assert cli.main(["nope.csv", "nope.csv"]) == 2


def test_api_flow():
    c = TestClient(api.app)
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/").status_code == 200
    s = c.get("/api/samples/sample").json()
    body = {"blotter": s["blotter"], "broker": s["broker"], "use_model": False}
    r = c.post("/api/runs?job=sample", json=body).json()
    assert r["status"] == "breaks"
    assert c.get("/api/runs").json()[0]["id"] == r["id"]
    assert c.post(f"/api/runs/{r['id']}/summary?use_model=false").json()["source"] == "template"
    assert c.post("/api/runs", json={**body, "broker": "x"}).status_code == 422
