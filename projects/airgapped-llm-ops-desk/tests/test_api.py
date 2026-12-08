import asyncio
import socket
import threading
import time

import pytest
from fastapi.testclient import TestClient

from opsdesk.api import app, create_app

client = TestClient(app)


def test_health_examples_metrics():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/examples").json()["examples"]) == 7
    m = client.get("/metrics")
    assert m.status_code == 200 and 'gpu_xid_errors{node="gpu-n3",gpu="0",xid="79"} 1' in m.text


def test_fault_changes_findings_and_reset_restores():
    before = len(client.get("/gpu").json()["findings"])
    assert client.post("/gpu/fault").json()["first_time"]
    assert len(client.get("/gpu").json()["findings"]) == before + 1
    assert not client.post("/gpu/fault").json()["first_time"]
    client.post("/reset")
    assert len(client.get("/gpu").json()["findings"]) == before


def test_ask_two_step_flow():
    d = client.post("/ask", json={"question": "Will a 70B model at Q4_K_M with 8k context "
                                  "fit on a 48 GB GPU?", "narrate": False}).json()
    assert d["ask_id"] and "does not fit" in d["answer"] and "Q3_K_M" in d["answer"]
    f = client.post("/narrate", json={"ask_id": d["ask_id"]}).json()
    assert f["source"] == "template" and "gateway" in f["label"]
    assert client.post("/narrate", json={"ask_id": d["ask_id"]}).status_code == 404


def test_principal_changes_the_answer():
    q = {"question": "What is the bore tolerance of the Alpha-7 actuator housing?"}
    assert client.post("/ask", json=q).json()["source"] == "abstain"
    ok = client.post("/ask", json={**q, "principal": "alpha-engineer"}).json()
    assert "0.05 mm" in ok["answer"] and ok["evidence"] == ["a01"]
    assert client.post("/ask", json={**q, "principal": "root"}).status_code == 422


def test_ingest_xml_endpoint():
    s = client.get("/examples").json()["xml_samples"]
    bad = client.post("/ingest-xml", json={"xml": s["hostile"], "principal": "alpha-engineer"})
    assert bad.json()["accepted"] is False
    ok = client.post("/ingest-xml", json={"xml": s["valid"], "principal": "alpha-engineer"})
    assert ok.json()["accepted"] is True
    assert client.post("/ingest-xml", json={"xml": "x" * 9000}).status_code == 422
    assert any(e["event"] == "ingested" for e in client.get("/audit").json()["events"])
    client.post("/reset")


def test_body_limit_and_eval_endpoint():
    assert client.get("/eval").json()["passed"] is True
    r = client.post("/ask", content=b"x" * 70000, headers={"content-type": "application/json"})
    assert r.status_code == 413


@pytest.fixture
def live_url():
    import uvicorn
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(), port=port, log_level="error"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    t.join(5)


def test_agent_over_real_mcp_http(live_url):
    from opsdesk import agent
    res = asyncio.run(agent.run_tools("Why is gpu-n3 failing?", "ops-team", live_url + "/mcp"))
    assert [s["tool"] for s in res["steps"]] == ["gpu_health", "search_docs"]
    assert res["steps"][0]["result"]["findings"][0]["code"] == "xid79"
