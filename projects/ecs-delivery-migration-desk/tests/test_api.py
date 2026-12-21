def test_health_and_page(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["llm_gateway"] is False and h["modules"] == 7 and h["stacks"] == 3
    page = client.get("/").text
    assert "ECS delivery and migration desk" in page and "Try this" in page


def test_catalog(client):
    c = client.get("/api/catalog").json()
    assert len(c["stacks"]) == 3 and len(c["plans"]) == 4 and len(c["workflows"]) == 4 and len(c["migrations"]) == 4
    assert sum(p["guided"] for p in c["plans"]) == 3


def test_stack_and_plan_endpoints(client):
    s = client.get("/api/stack/staging").json()
    assert s["env"] == "staging" and "aws_msk_cluster" in s["resources"]
    assert client.get("/api/stack/nope").status_code == 404
    assert client.get("/api/plan/dev-add-worker").json()["verdict"] == "pass"
    assert client.get("/api/plan/prod-rds-upgrade").json()["verdict"] == "block"
    assert client.get("/api/plan/nope").status_code == 404


def test_pipeline_endpoints(client):
    assert client.get("/api/pipeline/oidc-digest-release").json()["verdict"] == "pass"
    assert client.get("/api/pipeline/static-keys-latest").json()["verdict"] == "block"
    assert client.get("/api/pipeline/nope").status_code == 404
    gen = client.get("/api/pipeline-generated/claims-api").json()
    assert "reusable-build.yml" in gen["files"] and "release.yml" in gen["files"]


def test_migration_and_taskdef_endpoints(client):
    r = client.get("/api/migration/claims-api-wrong-health-path").json()
    assert r["outcome"] == "rolled_back" and r["active_revision"] == 41
    assert any("CodeBuild" in m["legacy"] for m in r["mapping"])
    assert client.get("/api/migration/nope").status_code == 404
    td = client.get("/api/taskdef/notifications-worker").json()
    assert td["family"] == "notifications-worker" and "DB_PASSWORD" not in {e["name"] for e in td["containerDefinitions"][0]["environment"]}
    assert client.get("/api/taskdef/nope").status_code == 404


def test_eval_and_narrate(client):
    assert client.get("/api/eval").json()["passed"] is True
    n = client.post("/api/narrate", json={"kind": "stack", "id": "prod-rds-upgrade"}).json()
    assert n["tier"] == "offline" and n["grounded"] and "blocking" in n["text"]
    assert client.post("/api/narrate", json={"kind": "pipeline", "id": "static-keys-latest"}).json()["tier"] == "offline"
    m = client.post("/api/narrate", json={"kind": "migration", "id": "claims-api-wrong-health-path"}).json()
    assert m["tier"] == "offline" and "41" in m["text"]
    assert client.post("/api/narrate", json={"kind": "bogus", "id": "x"}).status_code == 422
    assert client.post("/api/narrate", json={"kind": "stack", "id": "nope"}).status_code == 404
