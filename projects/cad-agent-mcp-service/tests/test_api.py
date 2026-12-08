import time

from conftest import AGENT, VIEWER


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "CAD agent service" in client.get("/").text


def test_job_api_runs_a_sample_and_exposes_the_record(client):
    sample = client.get("/api/samples").json()["jobs"]["secret"]["code"]
    job = client.post("/api/jobs", json={"tool": "run_cad_script", "args": {"code": sample}},
                      headers=AGENT).json()
    for _ in range(100):
        v = client.get(f"/api/jobs/{job['id']}").json()
        if v["status"] not in ("queued", "running"):
            break
        time.sleep(0.1)
    assert v["status"] == "denied" and v["result"]["denied"]
    assert v["audit_records"]


def test_job_api_requires_token_and_scope(client):
    r = client.post("/api/jobs", json={"tool": "run_cad_script", "args": {"code": "x=1"}})
    assert r.status_code == 401
    r = client.post("/api/jobs", json={"tool": "run_cad_script", "args": {"code": "x=1"}},
                    headers=VIEWER).json()
    assert r["status"] == "rejected"


def test_onboarding_flow_is_timed_and_ordered(client):
    s = client.post("/api/onboard/start").json()["id"]
    bad = client.post("/api/onboard/step", json={"session": s, "step": "handshake"}).json()
    assert "next step is register" in bad["error"]
    for step in ("register", "handshake", "first-scored-run"):
        r = client.post("/api/onboard/step", json={"session": s, "step": step}).json()
    assert r["done"] and r["result"]["gate"] == "PASS" and r["elapsed_s"] < 30


def test_onboarding_read_only_identity_is_refused(client):
    s = client.post("/api/onboard/start").json()["id"]
    client.post("/api/onboard/step", json={"session": s, "step": "register",
                                           "scopes": ["cad:read"]})
    client.post("/api/onboard/step", json={"session": s, "step": "handshake"})
    r = client.post("/api/onboard/step", json={"session": s, "step": "first-scored-run"}).json()
    assert "refused" in r["error"]


def test_design_endpoint_and_audit_chain(client):
    d = client.post("/api/design", json={"brief": client.get("/api/samples").json()
                                         ["briefs"][1]["brief"]}).json()
    assert d["status"] == "designed" and d["svg"].startswith("<svg")
    assert client.get("/api/audit").json()["chain"]["ok"]


def test_unknown_provider_is_rejected(client):
    r = client.post("/api/design", json={"brief": "plate 10 x 10 x 5 mm", "provider": "x"})
    assert r.status_code == 422
