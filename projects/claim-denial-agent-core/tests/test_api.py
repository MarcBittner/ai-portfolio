def run(client, cid, **kw):
    return client.post("/api/run", json={"session": "abcd1234", "claim_id": cid, **kw}).json()


def test_health_and_claims(client):
    assert client.get("/health").json()["status"] == "ok"
    d = client.get("/api/claims").json()
    assert len(d["claims"]) == 8 and "submit" in d["tools"]


def test_approval_gate_then_submit_then_idempotent(client):
    r = run(client, "CLM-1003")
    assert r["outcome"] == "awaiting_approval" and r["review"]["id"] == 1
    assert client.post("/api/review/1/approve", json={"note": "x"}).status_code == 422
    done = client.post("/api/review/1/approve", json={"note": "checked auth"}).json()["run"]
    assert done["outcome"] == "done" and "edi_837" in [t["note"] for t in done["trace"] if t["tool"] == "submit"][0]
    assert client.post("/api/review/1/approve", json={"note": "again"}).status_code == 404
    again = run(client, "CLM-1003")
    assert again["outcome"] == "awaiting_approval"
    done2 = client.post("/api/review/2/approve", json={"note": "second"}).json()["run"]
    assert done2["outcome"] == "stopped" and "duplicate prevented" in done2["reason"]


def test_same_claim_other_customer_other_settings(client):
    a = run(client, "CLM-1001", customer="northside")
    b = run(client, "CLM-1001", customer="pulse")
    assert a["outcome"] == "done" and b["outcome"] == "awaiting_approval"


def test_one_off_and_generalized_views_match(client):
    for cid in ("CLM-1002", "CLM-1005", "CLM-1007"):
        a, b = run(client, cid, view="generalized"), run(client, cid, view="one_off")
        assert [t["status"] for t in a["trace"]] == [t["status"] for t in b["trace"]]


def test_audit_chain_and_eval(client):
    run(client, "CLM-1002")
    a = client.get("/api/audit").json()
    assert a["chain"]["ok"] and a["entries"][0]["kind"] == "run_started"
    e = client.get("/api/eval").json()
    assert e["guard"]["caught"] == e["guard"]["bad_probes"] and e["generalize"]["mismatches"] == []


def test_unknown_claim(client):
    assert client.post("/api/run", json={"session": "abcd1234", "claim_id": "nope"}).status_code == 404
