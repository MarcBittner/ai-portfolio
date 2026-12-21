def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_pipeline_reports_calibration_improvement(client):
    d = client.post("/api/pipeline").json()
    assert d["offline"]["fleet"]["ece_calibrated"] < d["offline"]["fleet"]["ece_raw"]


def test_evaluate_scene_examples(client):
    e = client.get("/api/evaluate", params={"split": "shifted", "tau": 0.7}).json()
    assert [p["policy"] for p in e["policies"]][:2] == ["learned planner only", "classical planner only"]
    ex = client.get("/api/examples", params={"tau": 0.5}).json()
    i = next(v[0] for v in ex.values() if v)
    s = client.get("/api/scene", params={"index": i, "tau": 0.5}).json()
    assert s["decision"] in ("use learned plan", "fall back to classical planner")


def test_bad_split_rejected(client):
    assert client.get("/api/evaluate", params={"split": "nope"}).status_code == 422


def test_index_served(client):
    assert "fall-back gate" in client.get("/").text
