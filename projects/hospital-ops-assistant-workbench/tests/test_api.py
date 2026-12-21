def test_health_and_context(client):
    assert client.get("/health").json()["status"] == "ok"
    c = client.get("/api/context").json()
    assert len(c["scenarios"]) == 12 and c["ranking"][0]["ready"]


def test_rank_endpoint_changes_with_systems(client):
    a = client.post("/api/rank", json={"systems": ["ehr_scheduling", "sms", "crm"]}).json()["ranking"]
    b = client.post("/api/rank", json={"systems": ["ehr_scheduling", "sms", "crm", "voice"]}).json()["ranking"]
    assert [r["id"] for r in a if r["ready"]] != [r["id"] for r in b if r["ready"]]


def test_chat_round_trip_books(client):
    r = client.post("/api/chat", json={"session": "abcd1234"}).json()
    assert r["to"] == "greet"
    for t in ("yes", "03/14/1962", "1", "yes"):
        r = client.post("/api/chat", json={"session": "abcd1234", "state": r["state"], "text": t, "use_model": False}).json()
    assert r["state"]["outcome"] == "booked" and r["tools"][0]["tool"] == "ehr.book"
    m = client.get("/api/monitor").json()
    assert m["outcomes"]["booked"] >= 1


def test_chat_rejects_forged_state(client):
    r = client.post("/api/chat", json={"session": "abcd1234", "state": {"node": "end"}, "text": "x"})
    assert r.status_code == 422


def test_eval_ab_and_scenario(client):
    assert client.get("/api/eval/v2").json()["pass_rate"] == 1.0
    assert client.get("/api/eval/v9").status_code == 404
    assert client.get("/api/ab").json()["regressions"] == []
    assert client.get("/api/scenario/s02/v1").json()["pass"] is False
    assert client.get("/api/scenario/zz/v1").status_code == 404
    assert client.get("/api/flow").json()["nodes"][-1] == "end"
