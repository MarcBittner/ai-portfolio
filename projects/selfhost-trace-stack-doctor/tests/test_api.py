from stackdoctor import data


def test_health(client):
    assert client.get("/health").json()["scenarios"] == 3


def test_run_each_scenario(client):
    for sid in data.scenarios():
        d = client.post("/api/run", json={"scenario": sid}).json()
        assert d["patch"]["status"] in ("ready", "needs-customer") and d["plan"]["rows"][1]["label"] == "10x"


def test_unknown_scenario(client):
    assert client.post("/api/run", json={"scenario": "nope"}).status_code == 404


def test_validate_edited_text(client):
    d = client.post("/api/run", json={"scenario": "broken"}).json()
    r = client.post("/api/validate", json={"compose": d["compose"]}).json()
    assert r["status"] == "not-ready" and r["blocking"] > 5


def test_explain_without_gateway_is_labelled_offline(client):
    r = client.post("/api/explain", json={"scenario": "grown", "audience": "oncall"}).json()
    assert r["tier"] == "offline" and "13" in r["text"]


def test_explain_unknown_audience(client):
    assert client.post("/api/explain", json={"scenario": "grown", "audience": "x"}).status_code == 422


def test_index(client):
    assert "Self-hosted trace stack doctor" in client.get("/").text
