from fastapi.testclient import TestClient

from findings.api import app
from findings.core import MAX_TRIES, sample_pipeline


def drained():
    pipeline = sample_pipeline()
    pipeline.drain()
    return pipeline


def by_rule(pipeline, rule):
    return next(f for f in pipeline.findings.values() if f["rule"] == rule)


def test_redelivery_makes_one_finding_with_an_owner_and_a_date():
    pipeline = drained()
    finding = by_rule(pipeline, "CVE-2026-0001")
    assert (finding["team"], finding["level"], finding["seen"], finding["due"]) == (
        "payments", "critical", 2, "2026-12-03")
    assert pipeline.counts["duplicate"] == 1


def test_unknown_repository_is_parked_then_replayed_once_mapped():
    pipeline = drained()
    assert [(m["tries"], m["body"]["repository"]) for m in pipeline.dead] == [(MAX_TRIES, "clip-exporter")]
    pipeline.assign_repo("clip-exporter", "thumbnail-worker", "dev")
    assert pipeline.dead == [] and by_rule(pipeline, "CVE-2026-0002")["team"] == "media"


def test_gate_blocks_on_critical_and_opens_only_after_a_clean_rescan():
    pipeline = drained()
    assert pipeline.gate("checkout-api")["pass"] is False
    finding = by_rule(pipeline, "CVE-2026-0001")
    pipeline.rescan(finding["id"], still_there=True)
    assert pipeline.gate("checkout-api")["pass"] is False
    pipeline.rescan(finding["id"], still_there=False)
    assert pipeline.gate("checkout-api")["pass"] is True


def test_gate_does_not_pass_while_messages_are_unprocessed():
    assert sample_pipeline().gate("checkout-api")["pass"] is False


def test_exception_needs_another_person_and_runs_out():
    client = TestClient(app)
    head = {"X-Session": "t1"}
    client.post("/api/work", headers=head)
    finding = next(f for f in client.get("/api/state", headers=head).json()["findings"]
                   if f["service"] == "checkout-api")
    ask = {"who": "sam.security", "approver": "sam.security", "reason": "vendor patch lands next sprint", "days": 10}
    url = f"/api/findings/{finding['id']}/exception"
    refused = client.post(url, json=ask, headers=head)
    assert refused.status_code == 422 and refused.json()["field"] == "approver"
    assert client.post(url, json=ask | {"who": "dev"}, headers=head).status_code == 200
    assert client.get("/api/gate/checkout-api", headers=head).json()["pass"] is True
    client.post("/api/advance", json={"days": 11}, headers=head)
    assert client.get("/api/gate/checkout-api", headers=head).json()["pass"] is False
    assert client.get("/api/gate/checkout-api", headers={"X-Session": "t2"}).json()["unprocessed"] > 0


def test_a_bad_scanner_message_names_the_field():
    client = TestClient(app)
    response = client.post("/api/messages", json={"source": "code-scan", "body": {"repo": "chat-relay"}})
    assert response.status_code == 422 and response.json()["field"] == "check_id"
