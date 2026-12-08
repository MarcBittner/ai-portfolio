def test_health(client):
    assert client.get("/health").json()["ok"] is True


def test_page(client):
    assert "Data room claim checker" in client.get("/").text


def test_diligence_offline(client):
    d = client.post("/api/diligence", json={"narrate": True}).json()
    assert d["counts"] == {"confirmed": 4, "contradicted": 3, "needs_review": 1, "no_data": 1}
    assert d["summary"]["source"] == "template" and "model summary not used" in d["summary"]["note"]
    assert d["compaction"]["chars_after"] < d["compaction"]["chars_before"]
    assert any(s["tool"] == "reconcile" and s["sub"] for s in d["trace"])


def test_ask_metric_and_abstain(client):
    r = client.post("/api/ask", json={"question": "What is net revenue retention for 2025?"}).json()
    assert r["answer"]["shown"] == "109.8%" and r["routed_by"] == "rules"
    r = client.post("/api/ask", json={"question": "What is the CAC payback period?"}).json()
    assert r["abstained"] is True


def test_ask_sql_segment(client):
    r = client.post("/api/ask", json={"question": "Which segment has the most MRR in December 2025?"}).json()
    assert r["answer"]["rows"][0][0] == "Logistics"


def test_sql_refusal_and_compose_http(client):
    assert client.post("/api/sql", json={"query": "DROP TABLE billing"}).status_code == 422
    assert client.post("/api/compose", json={"expr": "arr_2025 ** 2"}).status_code == 422
    assert client.post("/api/compose", json={"expr": "nrr_2025 - grr_2025"}).json()["shown"] == "22.0%"


def test_eval_endpoint(client):
    d = client.get("/api/eval?variant=no_paren_negative").json()
    assert d["gate"]["ok"] is False
    assert client.get("/api/eval?variant=nope").status_code == 404
