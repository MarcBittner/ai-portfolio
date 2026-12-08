from fastapi.testclient import TestClient

from landingzone import api, burn, evaluate, gates, intent, llm, note, render
from landingzone.samples import SAMPLES

client = TestClient(api.app)
SID = "test-session-1"


def wanted(sample):
    return intent.merge(SAMPLES[sample][1], {})[0]


def test_offline_eval_gate_passes():
    report = evaluate.run()
    assert report["passed"], report
    assert report["gates"]["safety"]["missed"] == 0


def test_alert_scenarios_match_their_labels():
    for name, spec in burn.SCENARIOS.items():
        assert burn.run(name)["severity"] == spec[4], name


def test_model_values_must_be_in_the_text():
    text = SAMPLES["new-brand"][1]
    got, source, rejected = intent.merge(text, {"brand": "Acorn Invites", "budget": 999999, "region": "eu-west-1"})
    assert source["brand"] == "model" and got.brand == "acorn-invites"
    assert got.budget == 18000 and got.region == "us-east-1"
    assert len(rejected) == 2


def test_risky_sample_is_blocked_whatever_the_model_says():
    text = SAMPLES["risky"][1]
    failed = {g["id"] for g in gates.evaluate(wanted("risky"), intent.risks(text)) if not g["ok"]}
    assert failed == {"slo", "budget", "safety"}


def test_rendered_files_keep_the_guardrails():
    files = render.render(wanted("new-brand"))
    prod = files["stacks/acorn-invites-prod/main.tf"]
    assert "endpoint_public_access  = false" in prod and "block_public_policy     = true" in prod
    assert "14.4 * 0.001" in files["monitoring/checkout-burn-rules.yaml"]
    prod_set = files["argocd/applicationsets.yaml"].split("name: storefront-prod")[1]
    assert "automated" not in prod_set


def test_note_rejects_invented_numbers(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("We lost 4000 orders.", "fallback", "small model"))
    assert "rejected" in note.write(burn.run("payment-outage"))["label"]


def test_sync_needs_approval_and_blocked_cannot_be_approved():
    ok = client.post("/api/plan", json={"session": SID, "request": SAMPLES["new-brand"][1]}).json()
    change = ok["change"]["id"]
    assert ok["model"]["tier"] == "offline"
    assert client.post(f"/api/changes/{change}/sync", json={"session": SID}).status_code == 409
    assert client.post(f"/api/changes/{change}/approve", json={"session": SID}).status_code == 200
    done = client.post(f"/api/changes/{change}/sync", json={"session": SID}).json()
    assert done["change"]["status"] == "synced"
    assert done["audit"][-1]["prev"] == done["audit"][-2]["hash"]
    bad = client.post("/api/plan", json={"session": SID, "request": SAMPLES["risky"][1]}).json()
    assert bad["change"]["status"] == "blocked"
    assert client.post(f"/api/changes/{bad['change']['id']}/approve", json={"session": SID}).status_code == 409


def test_pages_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "landing zone" in client.get("/").text
    assert client.post("/api/alerts", json={"scenario": "nope"}).status_code == 404
