import pytest

from azure_walkthrough import bicep, ops, review, samples, training, walkthrough
from azure_walkthrough.samples import Opts, render


def tpl(name="starter"):
    return bicep.parse(samples.sample_text(name))


def rules(t):
    return [f["rule"] for f in review.review(t)]


def test_parser_resolves_params_and_lines():
    t = bicep.parse("param loc string = 'eastus'\nvar p = 'web'\nresource st 'Microsoft.Storage/storageAccounts@2023-01-01' = {\n  name: '${p}store'\n  location: loc\n  properties: {\n    minimumTlsVersion: 'TLS1_0'\n  }\n}\n")
    r = t.resources[0]
    assert (r.name, r.get("location"), r.get("properties.minimumTlsVersion")) == ("webstore", "eastus", "TLS1_0")
    assert r.line_of("properties.minimumTlsVersion") == 7 and r.api == "2023-01-01"


@pytest.mark.parametrize("bad", ["resource x 'T@1' = [", "resource x 'T@1' = {\n name: \n}", "$$$"])
def test_parser_errors_name_a_line(bad):
    with pytest.raises(bicep.BicepError):
        bicep.parse(bad)


def test_hardened_has_no_findings_and_starter_has_many():
    assert rules(tpl("hardened")) == []
    assert {"nsg_open_mgmt", "storage_public_blob", "vm_password_auth", "iam_privileged_user", "subnet_small"} <= set(rules(tpl()))


def test_subnet_usable_addresses_reserve_five():
    assert review.subnet_usable("10.0.0.0/29") == 3 and review.subnet_usable("10.0.0.0/24") == 251


def test_near_misses_are_not_flagged():
    assert "nsg_open_mgmt" not in rules(bicep.parse(render(Opts(nsg="web_open"))))
    assert "storage_lrs_prod" not in rules(bicep.parse(render(Opts(env="dev", sku="Standard_LRS"))))
    assert "subnet_small" not in rules(bicep.parse(render(Opts(subnet="10.10.1.0/27"))))


def test_finding_cites_the_line_of_the_property():
    t = tpl()
    f = next(x for x in review.review(t) if x["rule"] == "storage_tls")
    assert t.resources[4].line_of("properties.minimumTlsVersion") == f["line"]


def test_role_guid_is_recognised():
    t = bicep.parse("resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = {\n  name: 'x'\n  properties: {\n    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '8e3af657-a8ff-443c-a75c-2fe8c4bcb635')\n    principalType: 'User'\n    description: 'bob'\n  }\n}\n")
    assert review.assignments(t)[0]["role"] == "Owner"


def test_walkthrough_covers_every_resource_with_values():
    t = tpl("hardened")
    w = walkthrough.build(t)
    assert len(w) == len(t.resources)
    vm = next(x for x in w if x["type"].endswith("virtualMachines"))
    values = {s["field"]: s["value"] for s in vm["steps"]}
    assert values["Availability options"] == "Availability zone 1" and values["Authentication type"] == "SSH public key"


def test_nsg_first_match_by_priority():
    t = tpl("broken-access")
    e = ops.effective_inbound(t, "203.0.113.7", 22)
    assert e["verdict"] == "blocked" and e["rule"] == "deny-mgmt" and e["priority"] == 200
    assert "never reached" in ops.diagnose_ssh(t)["cause"]
    assert ops.effective_inbound(tpl("hardened"), "10.1.2.3", 22)["verdict"] == "allowed"
    assert ops.effective_inbound(tpl("hardened"), "203.0.113.7", 22)["rule"] == "DenyAllInBound"


def test_contributor_cannot_read_blobs():
    d = ops.diagnose_blob_403(tpl("broken-access"))
    assert "no blob data actions" in d["cause"] and "Storage Blob Data Reader" in d["fix"]
    assert "holds Storage Blob Data Reader" in ops.diagnose_blob_403(tpl("hardened"))["cause"]


def test_metrics_read_the_config():
    m = {x["metric"]: x for x in ops.read_metrics(tpl(), "disk-bound")}
    assert m["Disk IOPS Consumed Percentage"]["status"] == "high" and "Premium SSD" in m["Disk IOPS Consumed Percentage"]["reading"]
    assert all(x["status"] == "ok" for x in ops.read_metrics(tpl(), "steady"))


def test_records_and_grading():
    recs = training.records(tpl(), "t")
    assert {r["kind"] for r in recs} == {"provision", "review", "troubleshoot"} and all(r["checks"] for r in recs)
    st = next(r for r in recs if r["id"] == "walk:st")
    weak = training.grade(st, "Create the storage account and pick LRS.")
    full = training.grade(st, " ".join(st["checks"]))
    assert weak["score"] < 0.5 and "LRS" in weak["found"] and weak["missing"] and full["score"] == 1.0
    assert training.jsonl(recs).count("\n") == len(recs)
