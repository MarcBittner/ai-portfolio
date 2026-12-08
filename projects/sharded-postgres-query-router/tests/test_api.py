def test_health(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["gateway"] is False


def test_cases_and_page(client):
    d = client.get("/api/cases").json()
    assert d["cases"][0]["guided"] == 1 and "orders(" in d["schema"]
    assert "Sharded" in client.get("/").text


def test_route_scatter_and_validation(client):
    r = client.post("/api/route", json={"sql": "SELECT region, COUNT(*) AS n FROM orders "
                                                "GROUP BY region ORDER BY region",
                                         "shards": 8}).json()
    assert r["plan"]["kind"] == "scatter" and r["result"]["equal"] is True
    assert client.post("/api/route", json={"sql": "SELECT 1", "shards": 3}).status_code == 422
    assert client.post("/api/route", json={"sql": "x" * 3000}).status_code == 422


def test_route_blocked_write_has_a_reason(client):
    r = client.post("/api/route", json={"sql": "DELETE FROM orders WHERE region = 'EU'"}).json()
    assert r["plan"]["kind"] == "blocked" and "two-phase" in r["plan"]["reasons"][0]


def test_bad_proposal_endpoint(client):
    ids = [b["id"] for b in client.get("/api/bad-proposals").json()]
    for i in ids:
        assert client.post("/api/bad-proposals", json={"id": i}).json()["accepted"] is False
    assert client.post("/api/bad-proposals", json={"id": "nope"}).status_code == 404


def test_reshard_and_eval(client):
    assert client.post("/api/reshard", json={}).json()["cutover"] is True
    assert client.post("/api/reshard", json={"lose_write": True}).json()["cutover"] is False
    e = client.get("/api/eval").json()
    assert e["gate"] is True and e["passed"] == e["total"]
