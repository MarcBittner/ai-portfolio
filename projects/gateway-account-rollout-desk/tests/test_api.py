def test_health(client):
    assert client.get("/health").json()["accounts"] == 6


def test_portfolio_sorted_by_risk(client):
    a = client.get("/api/portfolio").json()["accounts"]
    assert [x["score"] for x in a] == sorted((x["score"] for x in a), reverse=True) and a[0]["tier"] == "at_risk"


def test_account_and_update_offline(client):
    r = client.post("/api/account", json={"account_id": "ridge-logistics", "use_model": False}).json()
    assert r["signals"] and r["checklist"]
    u = client.post("/api/update", json={"result": r}).json()
    assert u["text"].startswith("Hi Ridge Logistics") and u["tier"] == "offline"


def test_errors(client):
    assert client.post("/api/account", json={"account_id": "nope"}).status_code == 404
    assert client.post("/api/account", json={"account_id": "lantern-edu", "config": "a: ["}).status_code == 422
    assert client.post("/api/update", json={"result": {}}).status_code == 422


def test_eval_and_index(client):
    assert client.get("/api/eval").json()["tiers_total"] == 6
    assert "<html" in client.get("/").text
