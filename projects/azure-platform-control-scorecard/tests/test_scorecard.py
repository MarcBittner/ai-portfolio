import json

from fastapi.testclient import TestClient

from scorecard.api import app

client = TestClient(app)


def cards(response):
    assert response.status_code == 200, response.text
    return {c["id"]: c for c in response.json()["cards"]}


def test_every_sample_fix_together_meets_every_target():
    fixed = []
    before = cards(client.post("/api/sample", json={"fixed": fixed}))
    assert len(before) == 6 and not any(c["ok"] for c in before.values())
    fixed = [i["key"] for c in before.values() for i in c["items"]]
    after = cards(client.post("/api/sample", json={"fixed": fixed}))
    assert [c["id"] for c in after.values() if not c["ok"]] == []


def test_own_output_is_scored_and_each_fix_names_its_resource():
    rid = "/subscriptions/x/resourceGroups/rg/providers/Microsoft.Storage/storageAccounts/"
    resources = [{"id": rid + "a", "tags": {"Owner": "me"}}, {"id": rid + "b", "tags": None}]
    roles = [{"principalName": "boss", "principalType": "User", "roleDefinitionName": "Owner", "scope": "/subscriptions/x"},
             {"principalName": "eyes", "principalType": "User", "roleDefinitionName": "Reader", "scope": "/subscriptions/x"}]
    body = {"resources": json.dumps(resources), "roles": json.dumps(roles), "state": rid.upper() + "A\n", "tags": "owner"}
    got = cards(client.post("/api/own", json=body))
    assert (got["tags"]["value"], got["iac"]["value"], got["access"]["value"]) == ("50.0%", "50.0%", "1 standing")
    assert rid + "b" in got["tags"]["items"][0]["fix"] and rid + "b" in got["iac"]["items"][0]["fix"]
    assert "whole subscription" in got["access"]["items"][0]["why"]


def test_wrong_input_names_the_box():
    for body, box in [({"resources": "{"}, "Resources"), ({"resources": "[1]"}, "Resources"), ({"resources": '[{"id":"/subscriptions/x"}]', "state": "nothing"}, "Terraform state IDs")]:
        r = client.post("/api/own", json=body)
        assert r.status_code == 422 and r.json()["detail"].startswith(box)


def test_evidence_lists_open_items_and_controls():
    text = client.post("/api/evidence/sample", json={}).text
    assert "GAP" in text and "CC6.3" in text and "sp-pipeline" in text
