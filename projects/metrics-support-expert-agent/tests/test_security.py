def test_query_cannot_hang_the_server_with_regex(client):
    r = client.post("/api/explain", json={"scenario": "slow-dashboard",
                                          "query": 'x{a=~"(a+)+$"}'})
    assert r.status_code == 422


def test_scenario_name_is_not_a_path(client):
    assert client.post("/api/explain", json={"scenario": "../../etc/passwd",
                                             "query": "x"}).status_code == 404


def test_garbage_query_is_a_422_not_a_500(client):
    for q in ("", "{{{", "rate("):
        assert client.post("/api/explain", json={"scenario": "graph-gaps",
                                                 "query": q}).status_code == 422
    r = client.post("/api/explain", json={"scenario": "graph-gaps",
                                          "query": "'; drop table x; --"})
    assert r.status_code == 200 and r.json()["matched_series"] == 0
