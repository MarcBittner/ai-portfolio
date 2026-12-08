def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_config_and_compare(client):
    assert len(client.get("/api/config").json()["goals"]) == 3
    rows = client.get("/api/compare?workload=rl-longtail&pressure=storm").json()["rows"]
    assert [r["letter"] for r in rows] == list("ABCDEF")
    assert client.get("/api/compare?workload=x").status_code == 404


def test_run(client):
    r = client.get("/api/run/auto-spot-ckpt?workload=rl-longtail&pressure=storm").json()
    assert r["done"] == 240 and r["timeline"]
    assert client.get("/api/run/nope").status_code == 404


def test_advise_offline_falls_back_to_code(client):
    r = client.post("/api/advise", json={"goal": "fast-by-budget", "workload": "rl-longtail", "pressure": "storm"}).json()
    assert r["tier"] == "offline" and r["verdict"] == "unparseable" and r["shown"] == r["code_pick"]
    assert client.post("/api/advise", json={"goal": "x"}).status_code == 404


def test_narrate_offline_template(client):
    r = client.post("/api/narrate", json={"policy": "auto-spot", "workload": "opd-uniform", "pressure": "calm"}).json()
    assert r["tier"] == "offline" and "rollouts" in r["text"]


def test_advise_with_stub_model(client, monkeypatch):
    from rolloutsched import llm
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.Answer("D", "free", "stub"))
    r = client.post("/api/advise", json={"goal": "fast-by-budget", "workload": "rl-longtail", "pressure": "storm"}).json()
    assert r["model_pick"] == "D" and r["verdict"] == "optimal" and r["shown"] == "D"


def test_eval_endpoint(client):
    r = client.get("/api/eval").json()
    assert r["passed"] == r["total"]


def test_index(client):
    assert "text/html" in client.get("/").headers["content-type"]
