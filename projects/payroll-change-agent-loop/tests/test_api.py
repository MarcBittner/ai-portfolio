from fastapi.testclient import TestClient

from change_loop import api

c = TestClient(api.app)


def run(tid="br-13th-month", **kw):
    return c.post("/api/run", json={"ticket_id": tid, "mode": "scripted", **kw})


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "payroll-change-agent-loop" in c.get("/").text


def test_run_then_approve_chains_the_audit_log():
    r = run().json()
    assert r["status"] == "READY_FOR_REVIEW"
    a = c.post("/api/approve", json={"run_id": r["id"]}).json()
    r2 = run("pt-top-bracket").json()
    b = c.post("/api/approve", json={"run_id": r2["id"]}).json()
    assert b["prev"] == a["hash"] and len(c.get("/api/audit").json()) >= 2
    assert c.post("/api/approve", json={"run_id": r["id"]}).status_code == 409


def test_refused_run_cannot_be_approved():
    r = run("es-vague").json()
    assert r["status"] == "REFUSED"
    assert c.post("/api/approve", json={"run_id": r["id"]}).status_code == 409


def test_edited_text_needs_the_model():
    assert run(text="something else").status_code == 409


def test_unknown_inputs():
    assert run("nope").status_code == 404
    assert c.post("/api/approve", json={"run_id": "x"}).status_code == 404
    assert c.get("/api/rules/XX").status_code == 404
    assert c.post("/api/run", json={"ticket_id": "br-13th-month", "mode": "x"}).status_code == 422


def test_eval_endpoint():
    assert c.get("/api/eval").json()["pass"] is True
