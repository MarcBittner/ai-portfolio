def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_sign_flow(client):
    r = client.post("/api/teams/informal/sign", json={"priority": "p3", "who": "CTO"}).json()
    row = next(x for x in r["how_we_work"]["rows"] if x["id"] == "p3")
    assert row["missing"] == ["Dana"]
    r = client.post("/api/teams/informal/sign", json={"priority": "p3", "who": "Dana"}).json()
    assert next(x for x in r["how_we_work"]["rows"] if x["id"] == "p3")["status"] == "agreed"


def test_wrong_signer_rejected(client):
    r = client.post("/api/teams/informal/sign", json={"priority": "p3", "who": "Omar"})
    assert r.status_code == 422


def test_held_and_reset(client):
    r = client.post("/api/teams/informal/one-on-one", json={"name": "Omar"}).json()
    assert r["people"]["overdue"] == 4
    assert client.post("/api/teams/informal/reset").json()["people"]["overdue"] == 5


def test_unknown_team(client):
    assert client.get("/api/teams/nope").status_code == 404


def test_index(client):
    assert "rhythm desk" in client.get("/").text
