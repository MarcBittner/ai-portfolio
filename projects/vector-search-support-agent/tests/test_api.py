import json


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Vector search support agent" in client.get("/").text


def test_customers_listed_with_the_clean_one_first(client):
    cs = client.get("/api/customers").json()
    assert len(cs) == 5 and cs[0]["id"] == "docs-search"


def test_analyze_validator_and_ready_flag(client):
    a = client.post("/api/customers/tenant-filter/analyze").json()
    assert a["diagnosis"]["cause"] == "post_filter_starvation" and a["fix"]["ready"]
    assert a["risks"] and all(r["source"] for r in a["risks"])


def test_naive_preset_is_rejected(client):
    v = client.post("/api/customers/tenant-filter/validate", json={"preset": "naive"}).json()
    assert v["ready"] is False and any(not c["ok"] for c in v["checks"])


def test_unknown_customer_404_and_bad_query_422(client):
    assert client.post("/api/customers/nope/analyze").status_code == 404
    assert client.post("/api/customers/docs-search/search", json={"query": {"mode": "x"}}).status_code == 422


def test_published_docs_example_reproduces_through_the_search_api(client):
    a = client.post("/api/customers/slow-queries/analyze").json()
    body = json.loads(a["fix"]["docs_example"].split("query = ", 1)[1].split("\n\nr = ")[0])
    r = client.post("/api/customers/slow-queries/search", json={"query": body}).json()
    assert r["n"] == 10 and r["warm_ms"] <= 100


def test_reply_without_gateway_is_labelled_deterministic(client):
    r = client.post("/api/customers/missing-matches/reply").json()
    assert r["source"] == "deterministic"


def test_search_caps_top_k_and_text(client):
    r = client.post("/api/customers/docs-search/search",
                    json={"query": {"top_k": 99999, "text": "x" * 5000}}).json()
    assert r["query"]["top_k"] == 500 and len(r["query"]["text"]) == 200


def test_eval_endpoint(client):
    e = client.get("/api/eval").json()
    assert e["passed"] and e["cases"] == 30
