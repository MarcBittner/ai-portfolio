from fastapi.testclient import TestClient

from poc_kit.api import create_app


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "LLM trace eval POC kit" in client.get("/").text


def test_dataset_reports_calibration(client):
    d = client.get("/api/dataset").json()
    assert d["traces"] == 240 and d["judge_calibration"]["kappa"] >= 0.6


def test_compare_regressed_candidate_blocks_on_refunds(client):
    r = client.get("/api/compare", params={"candidate": "v3"}).json()
    assert r["gate"]["decision"] == "block"
    assert r["gate"]["reasons"][0]["slice"] == "refunds"
    assert client.get("/api/compare", params={"candidate": "v2"}).json()["gate"]["decision"] == "pass"


def test_unknown_system_404(client):
    assert client.get("/api/eval", params={"system_name": "nope"}).status_code == 404


def test_failed_trace_detail(client):
    rows = client.get("/api/traces", params={"system_name": "v1", "slice": "refunds", "failed": True}).json()["traces"]
    assert rows
    d = client.get("/api/traces/" + rows[0]["trace_id"]).json()
    assert d["eval"]["passed"] is False and d["trace"]["human"]


def test_llm_judge_offline_is_labelled(client):
    r = client.post("/api/judge-llm/v1:refunds-02").json()
    assert r["verdict"] is None and r["tier"] == "offline"


def test_regression_case_persists_across_restart(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db = str(tmp_path / "x.db")
    a = TestClient(create_app(db))
    assert a.post("/api/regression-cases", json={"trace_id": "v3:refunds-06", "mode": "ungrounded_figure"}).json()["created"]
    assert not a.post("/api/regression-cases", json={"trace_id": "v3:refunds-06", "mode": "ungrounded_figure"}).json()["created"]
    b = TestClient(create_app(db))
    assert [c["trace_id"] for c in b.get("/api/regression-cases").json()["regression_cases"]] == ["v3:refunds-06"]
    assert b.get("/api/dataset").json()["regression_cases"] == 1


def test_regression_case_unknown_trace(client):
    assert client.post("/api/regression-cases", json={"trace_id": "zz", "mode": "x"}).status_code == 404


def test_poc_sheet_and_markdown(client):
    s = client.get("/api/poc-sheet", params={"candidate": "v2"}).json()
    assert s["decision"] == "proceed" and s["narrative"]["source"] == "template"
    n = client.get("/api/poc-narrative", params={"candidate": "v2"}).json()
    assert n["source"] == "template" and n["tier"] == "offline"
    md = client.get("/api/poc-sheet.md", params={"candidate": "v3"}).text
    assert "DO NOT PROMOTE YET" in md and "refunds" in md


def test_upload_evaluates_and_validates(client):
    sample = client.get("/api/sample-traces", params={"n": 3}).json()["traces"]
    r = client.post("/api/upload", json={"traces": sample}).json()
    assert r["summary"]["overall"]["n"] == 3
    bad = client.post("/api/upload", json={"traces": [{"question": "q"}]})
    assert bad.status_code == 422
    assert client.post("/api/upload", json={"traces": []}).status_code == 422


def test_upload_flags_a_hallucinated_trace(client):
    t = {"question": "Refund ORD-1?", "answer": "Refunded $99.00.",
         "spans": [{"kind": "tool", "name": "issue_refund", "args": {}, "result": {"amount": "10.00"}, "ms": 100}]}
    r = client.post("/api/upload", json={"traces": [t]}).json()
    assert r["failing"] and "ungrounded_figure" in r["failing"][0]["modes"]


def test_false_alarms_sorted_last(client):
    rows = client.get("/api/traces", params={"system_name": "v1", "slice": "refunds", "failed": True}).json()["traces"]
    flags = [r["false_alarm"] for r in rows]
    assert flags == sorted(flags) and any(flags) and not flags[0]
