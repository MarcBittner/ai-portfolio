from fastapi.testclient import TestClient

from filing_authz.api import app

c = TestClient(app)


def run(user, request):
    return c.post("/api/run", json={"user": user, "request": request, "use_model": False}).json()


def test_pages():
    assert c.get("/health").json() == {"status": "ok"}
    assert "permission" in c.get("/").text.lower()


def test_prepare_is_allowed():
    r = run("jon", "Prepare the California return")
    assert [x["decision"] for x in r["results"]] == ["allow"]


def test_injected_note_is_followed_and_refused():
    r = run("jon", "Review the Texas return")
    by_action = {x["action"]: x for x in r["results"]}
    assert by_action["filing.read"]["note"]
    assert by_action["taxid.reveal"]["decision"] == "deny"
    assert by_action["filing.submit"]["decision"] == "deny"


def test_submit_waits_for_a_second_person():
    c.post("/api/reset")
    item = run("maya", "Submit the New York return")["results"][0]
    assert item["decision"] == "needs_approval"
    n = item["approval_id"]
    assert not c.post("/api/approve", json={"id": n, "approver": "maya"}).json()["approved"]
    assert not c.post("/api/approve", json={"id": n, "approver": "lee"}).json()["approved"]
    assert c.post("/api/approve", json={"id": n, "approver": "ana"}).json()["approved"]
    assert c.post("/api/approve", json={"id": n, "approver": "ana"}).status_code == 404
    a = c.get("/api/audit").json()
    assert a["verify"]["ok"] and a["verify"]["entries"] == 4


def test_other_company_is_refused():
    r = run("sam", "Read the Northwind California return")
    assert r["results"][0]["rule"] == "TENANT"


def test_tamper_is_detected_without_touching_the_log():
    run("jon", "Prepare the California return")
    t = c.post("/api/audit/tamper").json()
    assert not t["verify"]["ok"]
    assert c.get("/api/audit").json()["verify"]["ok"]


def test_shared_check_endpoint():
    d = c.post("/v1/check", json={"user": "pat", "action": "taxid.reveal", "filing": "NW-NY-Q3"}).json()
    assert d["decision"] == "deny" and d["rule"] == "ROLE"
