import pytest


def plan(client, cid="freightco", **kw):
    r = client.post("/api/plan", json={"customer": cid, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert "Network rollout planner" in html and "Technical details" in html


def test_customers_and_detail(client):
    cs = client.get("/api/customers").json()["customers"]
    assert [c["id"] for c in cs] == ["freightco", "clinicco", "ledgerco"] and cs[2]["has_current"]
    d = client.get("/api/customer/ledgerco").json()
    assert d["notes"] and "acls" in d["current_policy"] and client.get("/api/customer/zzz").status_code == 404


@pytest.mark.parametrize("cid", ["freightco", "clinicco", "ledgerco"])
def test_plan_is_ready_and_has_risks_with_sources(client, cid):
    j = plan(client, cid)
    assert j["ready"] and j["validation"]["passed"] == j["validation"]["total"]
    assert j["risks"] and all(r["sources_ok"] for r in j["risks"])
    assert j["router_plan"] and j["patterns"] and j["impact"]


def test_edited_requirements_change_the_plan(client):
    j = plan(client, requirements="allow group:eng -> orders-db:5432,5433 [n1]")
    assert j["policy"]["acls"][0]["dst"] == ["orders-db:5432,5433"] and j["ready"]


def test_bad_requirements_are_422(client):
    r = client.post("/api/plan", json={"customer": "freightco", "requirements": "grant everything"})
    assert r.status_code == 422 and "line 1" in r.json()["error"]


def test_a_requirement_the_plan_cannot_satisfy_is_not_ready(client):
    j = plan(client, requirements="allow group:ghosts -> orders-db:5432")
    assert not j["ready"] and j["validation"]["failing"] and "unknown source group:ghosts" in j["warnings"][0]


def test_check_diagnoses_and_verifies_fix(client):
    j = client.post("/api/check", json={"customer": "ledgerco"}).json()
    assert [c["code"] for c in j["causes"]][0] == "ROUTE-NOT-APPROVED"
    assert j["verified"] and j["after"]["passed"] == j["after"]["total"] and len(j["steps"]) == 2 and j["feedback"]
    assert j["before"]["passed"] < j["before"]["total"]


def test_check_needs_a_policy_for_a_greenfield_customer(client):
    assert client.post("/api/check", json={"customer": "freightco"}).status_code == 422


def test_check_accepts_a_pasted_policy_and_rejects_junk(client):
    good = plan(client)["policy_text"]
    j = client.post("/api/check", json={"customer": "freightco", "policy": good}).json()
    assert j["causes"] and j["verified"]
    assert client.post("/api/check", json={"customer": "freightco", "policy": "{nope"}).status_code == 422
    assert client.post("/api/check", json={"customer": "freightco", "policy": '{"acls": [1]}'}).status_code == 422


def test_probe_generated_and_current(client):
    ok = client.post("/api/probe", json={"customer": "freightco", "src": "eng1-laptop", "dst": "orders-db", "port": 5432}).json()
    assert ok["verdict"] == "allow" and ok["routers"] == ["aws-sr1", "aws-sr2"]
    no = client.post("/api/probe", json={"customer": "freightco", "src": "contractor1-laptop", "dst": "orders-db", "port": 5432}).json()
    assert no["verdict"] == "deny"
    cur = client.post("/api/probe", json={"customer": "ledgerco", "use": "current", "src": "analyst1-laptop", "dst": "ledger-sql", "port": 1433}).json()
    assert cur["verdict"] == "deny" and cur["route_state"] == "misrouted"


def test_probe_input_errors(client):
    base = {"customer": "freightco", "src": "eng1-laptop", "dst": "orders-db", "port": 5432}
    assert client.post("/api/probe", json={**base, "src": "nobody"}).status_code == 422
    assert client.post("/api/probe", json={**base, "dst": "not a thing"}).status_code == 422
    assert client.post("/api/probe", json={**base, "port": 0}).status_code == 422
    assert client.post("/api/probe", json={**base, "dst": "10.20.9.4", "port": 8443, "src": "contractor1-laptop"}).json()["verdict"] == "allow"


def test_explain_offline_is_labelled_template(client):
    j = client.post("/api/explain", json={"customer": "freightco", "kind": "impact", "key": "r1"}).json()
    assert j["tier"] == "offline" and "3 device" in j["text"]
    c = client.post("/api/explain", json={"customer": "ledgerco", "kind": "cause", "key": "ROUTE-NOT-APPROVED"}).json()
    assert "az-sr1" in c["text"] and c["grounded"]
    assert client.post("/api/explain", json={"customer": "ledgerco", "kind": "cause", "key": "TAG-MISSING"}).status_code == 404
    assert client.post("/api/explain", json={"customer": "freightco", "kind": "bogus", "key": "x"}).status_code == 422


def test_extract_offline_uses_reviewed_lines(client):
    j = client.post("/api/extract", json={"customer": "freightco"}).json()
    assert j["total"] == 4 and all(r["status"] == "offline" and r["chosen"] is None and r["expected"] for r in j["rows"])


def test_eval_and_library(client):
    assert client.get("/api/eval").json()["passed"]
    lib = client.get("/api/library").json()["patterns"]
    assert next(p for p in lib if p["id"] == "group-grants")["used_by"] == ["freightco", "clinicco", "ledgerco"]
    assert next(p for p in lib if p["id"] == "k8s-operator-proxy")["used_by"] == ["clinicco"]


def test_oversized_body_is_413(client):
    r = client.post("/api/plan", content="x" * 70_000, headers={"content-type": "application/json"})
    assert r.status_code == 413
