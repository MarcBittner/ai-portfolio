from refenv import evaluate


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Multi-cloud agent platform installer" in client.get("/").text


def test_scenarios_and_review(client):
    assert len(client.get("/api/scenarios").json()["scenarios"]) == 6
    r = client.post("/api/review", json={"scenario": "storefront-api"}).json()
    assert r["finding_ids"] == ["IMAGE_TAG_UNPINNED", "NO_RESOURCE_LIMITS", "OVER_BUDGET"]
    assert r["proposed"]["clouds"] == ["aws", "gcp"] and r["proposed"]["cost"]["monthly"] < r["requested"]["cost"]["monthly"]
    assert "terraform/aws/main.tf" in r["requested"]["files"] and "gitops/applicationset.yaml" in r["proposed"]["files"]


def test_bad_input(client):
    assert client.post("/api/review", json={"text": "name: x"}).status_code == 422
    assert client.post("/api/review", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/review", json={"text": "a" * 30000}).status_code in (413, 422)
    assert client.post("/api/intake", json={"brief": "x" * 5000}).status_code == 422


def test_intake_and_handoff(client):
    b = client.get("/api/scenario/storefront-api").json()["brief"]
    r = client.post("/api/intake", json={"brief": b}).json()
    assert r["tier"] == "offline" and "storefront-api" in r["spec_yaml"]
    h = client.post("/api/handoff", json={"scenario": "storefront-api"}).json()
    assert h["tier"] == "offline" and h["grounded"] and "$392.68" in h["text"]


def test_eval_gate_passes(client):
    res = client.get("/api/eval").json()
    assert res["pass"], res["metrics"]
    assert evaluate.run()["metrics"]["intake_exact"] == 1.0


def test_agent_platform_default_scenario(client):
    r = client.post("/api/review", json={}).json()
    assert r["finding_ids"] == ["IMAGE_TAG_UNPINNED", "NO_RESOURCE_LIMITS", "OVER_BUDGET"]
    assert r["proposed"]["clouds"] == ["aws", "gcp"]
    b = client.get("/api/scenario/agent-platform").json()["brief"]
    i = client.post("/api/intake", json={"brief": b}).json()
    assert "research-agent-api" in i["spec_yaml"]
