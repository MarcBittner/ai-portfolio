import json

import pytest
from fastapi.testclient import TestClient

from takeover.api import app
from takeover.estate import WORKLOADS

client = TestClient(app)
EVERY = [s["id"] for w in WORKLOADS for s in w["steps"]]


def rehearse(done, workload="claims-api"):
    return client.post("/api/rehearse", json={"done": done, "workload": workload}).json()


def test_removal_breaks_every_tie_until_its_step_is_done():
    nothing = rehearse([])
    assert (nothing["ready"], nothing["breaks"]) == (0, sum(len(w["ties"]) for w in WORKLOADS))
    everything = rehearse(EVERY)
    assert (everything["ready"], everything["breaks"]) == (len(WORKLOADS), 0)


def test_a_step_done_before_what_it_needs_does_not_count():
    early = rehearse(["claims-restore", "claims-backup"])["workloads"][0]
    assert len(early["breaks"]) == 4
    assert {e["id"] for e in early["early"]} == {"claims-restore", "claims-backup"}
    assert len(rehearse(["claims-restore", "claims-backup", "claims-owner"])["workloads"][0]["breaks"]) == 1


def test_every_tie_has_a_step_and_the_papers_follow():
    for w in WORKLOADS:
        ids = {s["id"] for s in w["steps"]}
        assert {t["fixed_by"] for t in w["ties"]} <= ids
        assert all(set(s["needs"]) <= ids for s in w["steps"])
    out = rehearse(["docs-kms"], "documents")
    assert "Done: Add our admin role" in out["plan"] and "Do not remove" in out["plan"]
    assert out["terraform"].count("import {") == 3 and "Escalate" in out["runbook"]


@pytest.mark.parametrize("cloud,total,high", [("azure", 3, 2), ("aws", 2, 1)])
def test_examples_list_outside_access(cloud, total, high):
    x = client.get(f"/api/example/{cloud}").json()
    r = client.post("/api/access", json=x).json()
    assert (r["total"], sum(f["high"] for f in r["found"])) == (total, high)


@pytest.mark.parametrize("text", ["", "nope", "{}", "[1]", '{"RoleDetailList": [3]}', "[" * 20000,
                                  json.dumps([{"principalName": "a"}])])
def test_bad_exports_name_the_field(text):
    r = client.post("/api/access", json={"text": text, "own": ""})
    assert r.status_code == 400 and r.json()["error"]["field"] == "text"


def test_odd_shapes_do_not_crash():
    odd = {"RoleDetailList": [{"RoleName": "x", "AssumeRolePolicyDocument": {"Statement": {"Effect": "Allow", "Principal": "*"}}, "AttachedManagedPolicies": None}]}
    assert client.post("/api/access", json={"text": json.dumps(odd)}).status_code in (200, 400)
    assert client.post("/api/rehearse", json={"done": [], "workload": "no"}).status_code == 404
    assert client.post("/api/access", json={"text": "x" * 200_001}).status_code == 413
