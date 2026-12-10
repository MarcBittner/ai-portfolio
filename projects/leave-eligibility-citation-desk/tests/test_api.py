from gate.domain import CASES

BY_ID = {c["id"]: c for c in CASES}


def test_pages(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Technical details" in client.get("/").text
    assert client.get("/api/eval").json()["gate"] == "pass"


def test_reviewer_supplies_missing_fact(client):
    run = client.post("/api/run", json={"message": BY_ID["missing-fact"]["message"]}).json()
    assert run["route"] == "person" and run["answer"] is None
    assert client.post("/api/resolve", json={"run": run["id"], "reviewer": "Sam"}).status_code == 422
    body = {"run": run["id"], "reviewer": "Sam", "facts": {"site_headcount": "75"}}
    done = client.post("/api/resolve", json=body)
    assert done.json()["eligible"] == ["fmla"]
    assert client.post("/api/resolve", json=body).status_code == 409
    assert client.get("/api/audit").json()[-1]["reviewer"] == "Sam"


def test_judgment_needs_a_note(client):
    run = client.post("/api/run", json={"message": BY_ID["aunt"]["message"]}).json()
    assert client.post("/api/resolve", json={"run": run["id"], "reviewer": "Sam"}).status_code == 422
    done = client.post("/api/resolve", json={"run": run["id"], "reviewer": "Sam", "note": "Aunt stood in as parent; records on file."})
    assert done.status_code == 200


def test_bad_values_rejected(client):
    run = client.post("/api/run", json={"message": BY_ID["missing-fact"]["message"]}).json()
    for facts in ({"site_headcount": "lots"}, {"state": "ZZ"}, {"salary": "1"}):
        assert client.post("/api/resolve", json={"run": run["id"], "reviewer": "Sam", "facts": facts}).status_code == 422


def test_bad_readings_refused(client):
    for bad in client.get("/api/bad-readings").json():
        assert client.post("/api/bad-readings", json={"id": bad["id"]}).json()["accepted"] is False
