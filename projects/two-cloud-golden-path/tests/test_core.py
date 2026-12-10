import pytest

from twocloud import gate, generate, rules
from twocloud.data import SAMPLES
from twocloud.intake import IntakeError, extract


def spec(name):
    return extract(SAMPLES[name]["text"])[0]


def ids(s):
    return {f["rule_id"] for f in rules.evaluate(s)}


def test_extract_messy_request_with_evidence():
    s, ev = extract(SAMPLES["transcript-scorer"]["text"])
    assert s["name"] == "transcript-scorer" and s["clouds"] == ["gcp", "aws"]
    assert s["ingress"] == "public" and s["data_class"] == "sensitive" and s["broad_role"] and s["secrets_in_env"]
    assert s["envs"] == ["staging", "prod"] and "admin role" in ev["broad_role"]


def test_empty_and_long_requests_rejected():
    with pytest.raises(IntakeError):
        extract("  ")
    with pytest.raises(IntakeError):
        extract("x " * 3000)


def test_each_fix_clears_its_own_finding_without_new_ones():
    s0 = spec("transcript-scorer")
    for rid in ids(s0):
        fixed = rules.apply_fix(s0, rid)
        assert rid not in ids(fixed) and ids(fixed) <= ids(s0) - {rid}


def test_one_spec_makes_both_clouds():
    files = generate.pack(rules.apply_all(spec("transcript-scorer")))
    assert "live/gcp/prod/transcript-scorer/terragrunt.hcl" in files
    assert "live/aws/staging/transcript-scorer/terragrunt.hcl" in files
    assert "google_cloud_run_v2_service" in files["modules/gcp-service/main.tf"]
    assert '["FARGATE"]' in files["modules/aws-service/main.tf"]
    assert "redrive_policy" in files["modules/aws-service/main.tf"]
    assert "datadog_monitor" in files["monitors/datadog.tf"]
    assert "needs: apply-staging" in files[".github/workflows/deploy.yml"]
    for body in files.values():
        assert body.count("{") == body.count("}")


def test_single_cloud_spec_makes_only_that_cloud():
    files = generate.pack(spec("report-export"))
    assert "modules/aws-service/main.tf" in files and "modules/gcp-service/main.tf" not in files


def test_roles_come_from_usage():
    r = generate.roles(spec("transcript-scorer"))
    assert "rds-db:connect" in r["aws"] and "roles/cloudsql.client" in r["gcp"]
    assert not any("editor" in x or "*" in x for v in r.values() for x in v)


@pytest.mark.parametrize("change,passed", [("open-db", False), ("quick-key", False), ("quiet-pager", False),
                                           ("scale-up", True), ("longer-retention", True)])
def test_gate_samples(change, passed):
    assert gate.check(gate.CHANGES[change]["diff"])["passed"] is passed


def test_gate_catches_what_the_unfixed_pack_would_ship():
    body = generate.pack(spec("transcript-scorer"))["modules/gcp-service/main.tf"]
    assert {v["rule_id"] for v in gate.check(body)["violations"]} == {"CG-001"}
