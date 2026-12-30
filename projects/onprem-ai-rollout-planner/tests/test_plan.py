import json

import pytest
from fastapi.testclient import TestClient

from rollout.api import app
from rollout.core import SAMPLE, Discovery, plan

client = TestClient(app)


def run(**change):
    return plan(Discovery(**{**SAMPLE, **change}))


def test_sizing_covers_demand_and_fits_memory():
    result = run(ha=False)
    s = result["sizing"]
    assert s["replicas"] * s["gpus_per_replica"] * SAMPLE["tokens_per_gpu"] >= s["demand_tokens_per_second"]
    assert s["gpus_per_replica"] * 80 * 0.9 >= s["memory_gb"]
    assert s["gpus"] == s["replicas"] * s["gpus_per_replica"]


def test_high_availability_adds_a_replica_on_a_second_node():
    single, ha = run(ha=False)["sizing"], run(ha=True)["sizing"]
    assert ha["replicas"] == single["replicas"] + 1
    assert ha["gpu_nodes"] >= 2


def test_replica_is_not_split_across_nodes():
    s = run(model="70b", precision="fp16", gpu="l40s-48", gpus_per_node=2)
    assert s["sizing"] is None
    assert "does not fit" in " ".join(s["risks"])


def test_missing_answers_become_questions_not_guesses():
    result = run(peak_percent=None, identity="unknown", network="unknown")
    assert result["sizing"] is None and result["manifests"] is None
    asked = " ".join(result["questions"])
    for word in ("busiest", "sign in", "outside network"):
        assert word in asked


def test_air_gapped_manifests_use_the_mirror_and_deny_outside_traffic():
    text = run(network="air-gapped")["manifests"]
    assert "image: registry.internal.example/" in text
    assert "policyTypes: [Ingress, Egress]" in text
    assert "0.0.0.0/0" not in text
    assert 'nvidia.com/gpu: "' in text


def test_saml_is_bridged_to_oidc():
    assert any("SAML" in r for r in run(identity="saml")["risks"])


@pytest.mark.parametrize("field,value", [("users", 0), ("peak_percent", 101), ("tokens_per_gpu", 0), ("model", "x")])
def test_wrong_input_names_the_field(field, value):
    response = client.post("/api/plan", json={**SAMPLE, field: value})
    assert response.status_code == 422
    assert response.json()["detail"].startswith(field)


def test_customer_name_cannot_break_the_yaml():
    result = run(customer="x\n  evil: true")
    assert "evil: true" not in result["manifests"]


def test_api_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    sample = client.get("/api/sample").json()
    assert client.post("/api/plan", json=sample).json()["sizing"]["gpus"] > 0
    assert "made up" in client.get("/").text
    json.dumps(sample)
