def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "llm_gateway": False}


def test_index(client):
    assert "Chaos experiment" in client.get("/").text


def test_topology_and_experiments(client):
    t = client.get("/api/topology").json()
    assert t["entry"] == "edge-gateway" and len(t["fixes"]) == 4
    e = client.get("/api/experiments").json()["experiments"]
    assert e[0]["held"] is False and sum(x["guided"] for x in e) == 3


def test_run_and_apply_fix(client):
    r = client.get("/api/run/pod_kill-session-cache").json()
    assert not r["held"] and "PodChaos" in r["manifest"] and r["suggested_fixes"]
    fixed = client.get("/api/run/pod_kill-session-cache?fixes=cache_second_replica").json()
    assert fixed["held"] and fixed["applied_fixes"] == ["cache_second_replica"]


def test_unknown_inputs_are_404(client):
    assert client.get("/api/run/nope").status_code == 404
    assert client.get("/api/run/az_loss-a?fixes=nope").status_code == 404


def test_postmortem_and_narrate_offline(client):
    p = client.get("/api/postmortem/az_loss-a").json()
    assert p["blameless_checked"] and p["contributing_factors"]
    n = client.post("/api/narrate", json={"kind": "postmortem", "id": "az_loss-a"}).json()
    assert n["tier"] == "offline" and n["grounded"] and "no gateway" in n["label"]
    assert client.post("/api/narrate", json={"kind": "bad", "id": "az_loss-a"}).status_code == 422


def test_eval_endpoint(client):
    e = client.get("/api/eval").json()
    assert e["passed"] == e["total"]
