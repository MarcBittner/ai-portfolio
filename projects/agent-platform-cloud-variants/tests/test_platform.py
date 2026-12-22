import pytest
from fastapi.testclient import TestClient

from variants import api, changes, contract, onboard, runtime

client = TestClient(api.app)


@pytest.mark.parametrize("cloud", contract.CLOUDS)
def test_every_shipped_variant_meets_the_contract(cloud):
    failed = [c for c in contract.check(cloud)["checks"] if not c["ok"]]
    assert failed == []


@pytest.mark.parametrize(
    "change,failing",
    [
        ("oci-public-api", "private_api"),
        ("oci-drop-calico", "network_policy"),
        ("azure-public-vault", "secret_store"),
        ("azure-fixed-nodes", "autoscaling"),
        ("aws-public-api", "private_api"),
        ("all-image-tag", "pinned_image"),
    ],
)
def test_gate_blocks_each_bad_change_for_the_right_reason(change, failing):
    result = changes.review(change)
    assert not result["allowed"]
    assert [f["id"] for f in result["failed"]] == [failing]


def test_gate_allows_a_harmless_change():
    result = changes.review("oci-node-size")
    assert result["allowed"] and "memory_in_gbs = 32" in result["diff"]


def test_a_missing_output_breaks_the_shared_interface():
    files = contract.load_files("oci")
    files["terraform/oci/outputs.tf"] = files["terraform/oci/outputs.tf"].replace('"secret_store_id"', '"vault"')
    row = contract.check("oci", files)["checks"][-1]
    assert not row["ok"] and row["detail"] == "output secret_store_id"


def test_onboarding_renders_and_refuses_bad_input():
    out = onboard.onboard("acme-prod", "oci", "us-ashburn-1", "large", "10.40.0.0/16")
    assert "node_max = 30" in out["files"]["acme-prod.tfvars"]
    assert "path: ./k8s/overlays/oci" in out["files"]["clusters/acme-prod/agents.yaml"]
    for bad in [("A", "oci", "us-ashburn-1", "large", "10.40.0.0/16"), ("acme", "oci", "eastus2", "large", "10.40.0.0/16"), ("acme", "azure", "eastus2", "small", "10.0.0.0/16")]:
        with pytest.raises(ValueError):
            onboard.onboard(*bad)


def test_crash_does_not_duplicate_the_order_unless_keys_are_off():
    assert runtime.run()["duplicate_orders"] == 0
    assert runtime.run(idempotency=False)["duplicate_orders"] == 1
    assert any(e["kind"] == "blocked" for e in runtime.run()["events"])


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert "every cloud" in client.get("/").text
    assert all(c["passed"] for c in client.get("/api/matrix").json())
    assert "oci_containerengine_cluster" in client.get("/api/files/oci").text
    assert client.post("/api/changes/nope").status_code == 404
    assert client.post("/api/onboard", json={"customer": "x", "cloud": "oci", "region": "us-ashburn-1", "size": "small", "network_cidr": "10.40.0.0/16"}).status_code == 422
