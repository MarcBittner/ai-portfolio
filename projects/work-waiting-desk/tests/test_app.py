from fastapi.testclient import TestClient

from wwd.api import app

client = TestClient(app)


def test_each_process_names_its_slow_step():
    for flow in client.get("/api/flows").json():
        found = client.get(f"/api/flows/{flow['id']}/measure").json()
        assert found["slowest"] == found["steps"][0]["step"]
        assert found["slowest"] in ("Match to purchase order", "Check the documents", "Intake check")


def test_check_holds_each_planted_fault():
    held = client.get("/api/flows/invoices/run").json()["held"]
    assert [r["id"] for r in held] == ["INV-4103", "INV-4106", "INV-4110", "INV-4113"]
    assert "Invoice $595 but purchase order $510" in held[0]["why"]
    assert len(client.get("/api/flows/onboarding/run").json()["held"]) == 4
    assert len(client.get("/api/flows/referrals/run").json()["held"]) == 4


def test_nothing_held_is_sent_without_a_person():
    url = "/api/flows/invoices/handoff"
    none = client.post(url, json={"decisions": {}}).json()
    assert len(none["records"]) == 12 and len(none["undecided"]) == 4
    some = client.post(url, json={"decisions": {"INV-4103": "approve", "INV-4106": "return"}}).json()
    sent = {r["id"]: r["approved_by"] for r in some["records"]}
    assert sent["INV-4103"] == "person" and "INV-4106" not in sent
    assert "No purchase order" in some["messages"][0]["text"]
    assert client.post(url, json={"decisions": {"INV-4101": "approve"}}).status_code == 422


def test_own_log_and_its_errors():
    log = ("item,step,ready,started,done\n"
           "a,Triage,2026-11-02 09:00,2026-11-02 10:00,2026-11-02 11:00\n"
           "a,Sign off,2026-11-02 11:00,2026-11-03 11:00,2026-11-03 11:30\n")
    assert client.post("/api/analyze", json={"csv": log}).json()["slowest"] == "Sign off"
    bad = client.post("/api/analyze", json={"csv": log.replace("2026-11-03 11:30", "soon")})
    assert bad.status_code == 422
    assert bad.json()["error"] == {
        "field": "done", "row": 3, "message": "Row 3: done is not a time like 2026-11-02 09:30."}
    assert client.post("/api/analyze", json={"csv": "a,b\n1,2"}).json()["error"]["field"] == "item"
    assert client.post("/api/analyze", json={}).json()["error"]["field"] == "csv"


def test_effect_is_a_projection_from_the_measured_wait():
    out = client.get("/api/flows/invoices/impact?minutes=6").json()
    assert out["held_share"] == 0.25
    assert out["wait_after"] == round(out["wait_before"] * 0.25, 1)
