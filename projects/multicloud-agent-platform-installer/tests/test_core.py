import pytest
import yaml

from refenv import checks, cost, fixes, render
from refenv.data import SCENARIOS
from refenv.spec import SpecError, parse


def spec(name="storefront-api", **kw):
    raw = yaml.safe_load(SCENARIOS[name].text)
    raw.update(kw)
    return parse(yaml.safe_dump(raw))


def ids(s):
    return {f["id"] for f in checks.spec_findings(s)}


def test_parse_rejects_unknown_field_and_bad_cloud():
    with pytest.raises(SpecError):
        parse("name: abc\nimage: x/y\nbogus: 1\n")
    with pytest.raises(SpecError):
        parse("name: abc\nimage: x/y\nclouds: [aws, oracle]\n")
    with pytest.raises(SpecError):
        parse("- not a mapping")


def test_sizing_and_cost_numbers():
    s = spec()
    assert cost.size(s) == {"vcpu": 2, "nodes": 2}
    ev = cost.evaluate(s)
    assert [p["monthly"] for p in ev["per_cloud"]] == [271.61, 121.07, 275.76]
    assert ev["monthly"] == pytest.approx(sum(p["monthly"] for p in ev["per_cloud"]))


def test_gcp_nodes_are_rounded_to_whole_zones():
    assert cost.gcp_layout(2) == (2, 1)
    assert cost.gcp_layout(3) == (3, 1)
    assert cost.gcp_layout(5) == (3, 2)


def test_azure_free_tier_has_no_sla_and_standard_when_slo_high():
    assert cost.azure_tier(spec(slo=99.5)) == "Free"
    assert cost.azure_tier(spec(slo=99.9)) == "Standard"
    assert cost.cluster_availability(spec(slo=99.5), "azure") < cost.cluster_availability(spec(slo=99.9), "azure")


def test_two_clouds_beat_one_on_uptime():
    s = spec()
    assert cost.availability(s, ["aws", "gcp"]) > cost.availability(s, ["aws"])
    assert cost.availability(s, ["aws"]) < 0.9995


def test_cheapest_subset_meets_slo_and_budget():
    s = spec()
    best = cost.cheapest_subset(s)
    assert best == ["aws", "gcp"]
    assert cost.meets(s, best)
    assert cost.cheapest_subset(spec(budget_usd=100)) is None


def test_findings_per_rule():
    assert ids(spec(tag="latest")) >= {"IMAGE_TAG_UNPINNED"}
    assert "NO_RESOURCE_LIMITS" in ids(spec(mem_limit_mb=None))
    assert "SINGLE_REPLICA_SLO" in ids(spec(replicas=1, slo=99.9))
    assert "SINGLE_REPLICA_SLO" not in ids(spec(replicas=1, slo=99.5))
    assert "RUNS_AS_ROOT" in ids(spec(run_as_root=True))
    assert "PLAINTEXT_SECRET" in ids(spec(env={"API_KEY": "abc", "LOG": "x"}))
    assert "PLAINTEXT_SECRET" not in ids(spec(env={"LOG": "x"}))
    assert ids(spec("batch-worker")) == set()


@pytest.mark.parametrize("cloud", ["aws", "gcp", "azure"])
def test_generated_terraform_parses_and_is_clean(cloud):
    s = spec(clouds=[cloud])
    files = render.render(s)
    assert checks.terraform_findings(files) == []
    assert "0.0.0.0/0" not in files[f"terraform/{cloud}/main.tf"].replace('!= "0.0.0.0/0"', "")


def test_broken_terraform_is_caught():
    bad = {"terraform/aws/main.tf": 'resource "x" "y" {'}
    assert [f["id"] for f in checks.terraform_findings(bad)] == ["TF_SYNTAX"]
    open_api = {"terraform/aws/main.tf": 'terraform {\n required_providers {\n aws = {\n source = "a"\n version = "5.0"\n }\n }\n}\nlocals {\n r = ["0.0.0.0/0"]\n}\n'}
    assert {"TF_PROVIDER_UNPINNED", "TF_OPEN_API_SERVER", "TF_UNTAGGED"} <= {f["id"] for f in checks.terraform_findings(open_api)}


def test_queue_resource_differs_per_cloud():
    files = render.render(spec())
    assert "aws_sqs_queue" in files["terraform/aws/main.tf"]
    assert "google_pubsub_topic" in files["terraform/gcp/main.tf"]
    assert "azurerm_servicebus_queue" in files["terraform/azure/main.tf"]
    assert "queue" not in render.render(spec(queue=False))["terraform/aws/main.tf"].lower().replace("sqs", "")


def test_helm_values_differ_only_in_cloud_keys():
    p = checks.parity(render.render(spec()))
    assert p["same_keys"] and p["unexpected"] == []
    assert {"ingress.className", "persistence.storageClass", "cloud"} <= set(p["differing"])


def test_parity_detects_drift():
    files = render.render(spec())
    v = yaml.safe_load(files["helm/values-gcp.yaml"])
    v["replicaCount"] = 9
    files["helm/values-gcp.yaml"] = yaml.safe_dump(v)
    assert checks.parity(files)["unexpected"] == ["replicaCount"]
    assert "HELM_DRIFT" in {f["id"] for f in checks.helm_findings(files)}


def test_gitops_floating_revision_is_caught():
    files = render.render(spec())
    files["gitops/applicationset.yaml"] = files["gitops/applicationset.yaml"].replace("v1.0.0", "main")
    assert "GITOPS_FLOATING_REVISION" in {f["id"] for f in checks.gitops_findings(files)}


def test_fixes_hold_when_rechecked():
    s = spec("risky-service")
    out = fixes.propose(s)
    assert {f["id"] for f in out["left"]} == {"IMAGE_TAG_UNPINNED"}
    assert out["spec"].secret_env == ["DB_PASSWORD"] and "DB_PASSWORD" not in out["spec"].env
    assert out["spec"].replicas == 2 and not out["spec"].run_as_root
    assert out["spec"].clouds == ["gcp"]


def test_four_nines_fix_adds_second_cloud():
    out = fixes.propose(spec("single-cloud-four-nines"))
    assert len(out["spec"].clouds) == 2 and out["left"] == []


def test_no_fix_when_nothing_meets():
    out = fixes.propose(spec(budget_usd=100))
    assert "OVER_BUDGET" in {f["id"] for f in out["left"]}
