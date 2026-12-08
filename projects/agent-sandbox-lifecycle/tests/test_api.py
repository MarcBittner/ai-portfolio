from sandbox_lifecycle import onboarding


def wait(client, rid, states=("preview_ready", "retired"), tries=80):
    import time
    for _ in range(tries):
        run = client.get(f"/api/runs/{rid}").json()
        if run["state"] in states:
            return run
        time.sleep(0.15)
    raise AssertionError(run)


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "text/html" in client.get("/").headers["content-type"]


def test_guided_flow_preview_review_retire(client):
    rid = client.post("/api/runs", json={"job": "benign", "banner": "Ship it", "live": False}).json()["id"]
    run = wait(client, rid, ("preview_ready",))
    assert run["preview_url"]
    page = client.get(run["preview_url"])
    assert "Ship it" in page.text and "sandbox" in page.headers["content-security-policy"]
    done = client.post(f"/api/runs/{rid}/review", json={"decision": "approve"}).json()
    assert done["state"] == "retired" and done["preview_url"] is None
    assert client.get(f"/preview/{rid}/").status_code == 410
    assert client.post(f"/api/runs/{rid}/review", json={"decision": "approve"}).status_code == 409


def test_egress_job_offline_explainer_is_labelled(client):
    rid = client.post("/api/runs", json={"job": "egress", "live": False}).json()["id"]
    run = wait(client, rid, ("retired",))
    assert run["verdict"] == "quarantined" and run["control"] == "egress"
    assert run["explanation"]["tier"] == "offline" and "deterministic" in run["explanation"]["label"]
    kinds = [e["kind"] for e in client.get(f"/api/runs/{rid}/audit").json()["entries"]]
    assert "sandbox.denied" in kinds and kinds[-1] == "sandbox.retired"


def test_live_explainer_without_gateway_falls_back_honestly(client):
    rid = client.post("/api/runs", json={"job": "setup", "live": True}).json()["id"]
    run = wait(client, rid, ("retired",))
    assert run["verdict"] == "failed" and run["explanation"]["tier"] == "offline"


def test_unknown_inputs_rejected(client):
    assert client.post("/api/runs", json={"job": "nope"}).status_code == 422
    assert client.post("/api/eval", json={"disable": ["nope"]}).status_code == 422
    assert client.get("/api/runs/zzz").status_code == 404


def test_audit_endpoints(client):
    audit = client.get("/api/audit").json()
    assert audit["ok"] is True and isinstance(audit["entries"], list) and audit["total"] == audit["count"]
    assert client.post("/api/audit/tamper-check").json()["detected"] is True


def test_onboarding_validation_and_timed_first_run(client):
    start = client.post("/api/onboard/start").json()
    defn = dict(start["definition"], name="payments-api", template="report-cli")
    assert client.post("/api/onboard/validate", json={"definition": defn}).json()["ok"]
    bad = dict(defn, mem_mb=9999, network_allow=["evil.example"])
    errs = client.post("/api/onboard/validate", json={"definition": bad}).json()["errors"]
    assert len(errs) == 2
    done = client.post("/api/onboard/finish", json={"token": start["token"], "definition": defn, "clicks": 3}).json()
    assert done["scored"] and done["clicks"] == 3 and done["seconds"] is not None
    assert onboarding.elapsed(start["token"]) is None
