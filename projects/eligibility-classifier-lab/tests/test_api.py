def test_health_and_meta(client):
    assert client.get("/health").json()["status"] == "ok"
    m = client.get("/api/meta").json()
    assert [c["name"] for c in m["candidates"]][0] == "retrieval-v1" and m["n_cases"] == 80
    assert m["gateway"] is False


def test_index_serves_page(client):
    r = client.get("/")
    assert r.status_code == 200 and "Eligibility classifier lab" in r.text


def test_run_returns_gate_and_registry(client):
    x = client.post("/api/run", json={"candidate": "retrieval-v2-wide"}).json()
    assert not x["gate"]["passed"] and "sleep" in x["gate"]["failing_slices"]
    assert client.get("/api/runs").json()[0]["id"] == x["run_id"]


def test_overrides_change_the_candidate(client):
    x = client.post("/api/run", json={"candidate": "retrieval-v2", "overrides": {"exclusions": False}}).json()
    assert x["report"]["candidate"] == "retrieval-v2*" and x["report"]["params"]["exclusions"] is False


def test_unknown_candidate_and_validation(client):
    assert client.post("/api/run", json={"candidate": "nope"}).status_code == 404
    assert client.post("/api/classify", json={"title": "x" * 500}).status_code == 422
    assert client.post("/api/regression", json={"run_id": 1, "case_id": "ZZZ"}).status_code == 404


def test_case_detail(client):
    rid = client.post("/api/run", json={"candidate": "retrieval-v2"}).json()["run_id"]
    d = client.get(f"/api/runs/{rid}/case/C014").json()
    assert d["judge"]["verdict"] == "wrong" and d["retrieved"][0]["rule"]
    assert client.get(f"/api/runs/{rid}/case/NOPE").status_code == 404


def test_pinned_regression_case_persists_and_is_idempotent(client):
    rid = client.post("/api/run", json={"candidate": "retrieval-v2"}).json()["run_id"]
    a = client.post("/api/regression", json={"run_id": rid, "case_id": "C014", "cluster": "c"}).json()
    b = client.post("/api/regression", json={"run_id": rid, "case_id": "C014", "cluster": "c"}).json()
    assert a["created"] and not b["created"] and a["case_id"] == b["case_id"]
    x = client.post("/api/run", json={"candidate": "retrieval-v2"}).json()
    assert x["report"]["n"] == 81 and x["report"]["slices"]["regression"]["n"] == 1
    assert x["gate"]["passed"], "a pinned failure sits outside the slice checks"
    again = client.post("/api/regression", json={"run_id": rid, "case_id": a["case_id"], "cluster": "c"})
    assert again.status_code == 200 and not again.json()["created"] and again.json()["case_id"] == a["case_id"]


def test_classify_one(client):
    x = client.post("/api/classify", json={"title": "Blood pressure monitor", "description": "upper arm"}).json()
    assert x["label"] == "ELIGIBLE" and x["retrieved"]


def test_llm_unconfigured_is_labelled(client):
    x = client.post("/api/llm/classify", json={"title": "Yoga mat"}).json()
    assert x["tier"] == "unconfigured" and x["label"] is None and x["trusted"] is False
