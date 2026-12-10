from fastapi.testclient import TestClient

from cra import audit, brief
from cra.api import app

client = TestClient(app)


def test_audit_finds_exactly_the_labelled_bugs():
    found = {f["key"] for f in audit.audit()["findings"]}
    assert found == {k for k, v in audit.LABELS.items() if v}


def test_row_guard_leaves_only_the_raw_query():
    assert [f["key"] for f in audit.audit(row_guard=True)["findings"]] == ["export_placements"]


def test_both_layers_close_every_leak_without_blocking_legitimate_reads():
    before, after = audit.audit(), audit.audit(True, True)
    assert after["findings"] == []
    assert after["legitimate_rows_served"] == before["legitimate_rows_served"]


def test_state_reviewer_may_read_but_not_write():
    assert audit.call("state_review", "state_audit", {"id": "case-101"}, True, True)["rows"]
    assert audit.call("reassign_case", "state_audit", {"id": "case-101"})["leaked"] == ["case-101"]
    assert audit.call("reassign_case", "state_audit", {"id": "case-101"}, row_guard=True)["rows"] == []


def test_brief_check_rejects_invented_findings_and_numbers():
    a = audit.audit()
    assert brief.verify("F1 is the most urgent.", a)[0]
    assert not brief.verify("F99 is the most urgent.", a)[0]
    assert not brief.verify("F1 exposes 5000 families.", a)[0]
    assert not brief.verify("F1 leaks 6 records.", a)[0]
    assert not brief.verify("Everything is fine.", a)[0]


def test_eval_gate_and_api():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/eval").json()["gate_pass"] is True
    r = client.post("/api/try", json={"endpoint": "get_case", "user": "cw_alder", "param": 3}).json()
    assert r["leaked"] == ["case-104"]
    assert client.post("/api/try", json={"endpoint": "nope", "user": "cw_alder"}).status_code == 404
    assert client.get("/").status_code == 200
