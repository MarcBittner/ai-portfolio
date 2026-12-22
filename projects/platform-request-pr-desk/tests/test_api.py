import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from reqdesk import logic, ticket
from reqdesk.app import STATE, app

client = TestClient(app)
MODULES = Path(__file__).parent.parent / "terraform" / "modules"


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def post(path, **body):
    return client.post(path, json=body or None)


def fields(**over):
    base = {"team": "claims", "item": "storage", "cloud": "aws", "env": "dev", "name": "scratch"}
    return {**base, **over}


def test_queue_is_triaged_and_the_urgent_production_request_is_first():
    first = client.get("/api/requests").json()["requests"][0]
    assert first["id"] == "REQ-1001"
    assert first["triage"]["priority"] == "P1"
    assert first["triage"]["cab"] is True


def test_card_data_write_access_fails_then_passes_and_needs_two_approvals():
    r = post("/api/requests/REQ-1001/pull-request").json()
    assert r["status"] == "Checks failed"
    assert post("/api/requests/REQ-1001/merge").status_code == 409

    client.put("/api/requests/REQ-1001", json=fields(team="billing", item="access", env="prod", data_class="pci",
                                                    level="read", name="card-settle", urgent=True))
    r = post("/api/requests/REQ-1001/pull-request").json()
    assert r["status"] == "Waiting for approval"
    assert r["missing"] == ["Platform", "Change board"]

    own = post("/api/requests/REQ-1001/approve", by="Dana Ortiz")
    assert own.status_code == 409 and "own change" in own.json()["detail"]
    post("/api/requests/REQ-1001/approve", by="Platform: Jordan Reyes")
    assert post("/api/requests/REQ-1001/merge").status_code == 409
    post("/api/requests/REQ-1001/approve", by="Change board: Robin Shah")
    r = post("/api/requests/REQ-1001/merge").json()
    assert r["status"] == "Merged"
    assert len(r["evidence"]["controls"]) == 5
    assert client.get("/api/requests").json()["ledger_ok"] is True


def test_an_edited_evidence_record_breaks_the_chain():
    STATE["ledger"][0]["approvals"] = []
    assert logic.chain_ok(STATE["ledger"]) is False


def test_non_production_internal_storage_is_self_service():
    rid = post("/api/requests", **fields()).json()["id"]
    r = post(f"/api/requests/{rid}/pull-request").json()
    assert r["status"] == "Ready to merge" and r["required"] == []


def test_missing_owner_tag_and_public_storage_are_refused():
    rid = post("/api/requests", **fields(public=True, owner_tag=False)).json()["id"]
    r = post(f"/api/requests/{rid}/pull-request").json()
    assert [c["name"] for c in r["checks"] if not c["ok"]] == ["Required tags", "No public data"]


def test_container_service_is_aws_only():
    assert post("/api/requests", **fields(item="service", cloud="gcp")).status_code == 422


@pytest.mark.parametrize("item,cloud", [("storage", c) for c in ("aws", "azure", "gcp")]
                         + [("access", c) for c in ("aws", "azure", "gcp")] + [("service", "aws")])
def test_generated_call_matches_the_module_variables(item, cloud):
    rid = post("/api/requests", **fields(item=item, cloud=cloud)).json()["id"]
    code = post(f"/api/requests/{rid}/pull-request").json()["pr"]["content"]
    module = (MODULES / f"{cloud}_{item}" / "main.tf").read_text()
    declared = dict(re.findall(r'variable "(\w+)" \{((?:.|\n)*?)\n\}', module))
    passed = set(re.findall(r"^  (\w+)\s+=", code, re.MULTILINE)) - {"source"}
    required = {n for n, body in declared.items() if "default" not in body}
    assert required <= passed <= set(declared)


def test_ticket_text_is_read_into_catalog_fields():
    found, how = ticket.read("Claims team needs read access to prod card data in AWS")
    assert how == "keyword rules"
    assert found == {"team": "claims", "item": "access", "cloud": "aws", "env": "prod", "data_class": "pci",
                     "level": "read"}
