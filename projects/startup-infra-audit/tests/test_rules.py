from collections import Counter

import pytest

from infraaudit.audit import AuditError, Session, scores, validate
from infraaudit.data import CLEAN, SAMPLE
from infraaudit.rules import PIN, RULES, scan


def rules_of(files):
    return Counter(f.rule for f in scan(files))


def test_sample_hits_every_pillar_and_all_three_clouds():
    found = scan(SAMPLE)
    assert {RULES[f.rule].pillar for f in found} == {"security", "reliability", "cost", "delivery", "observability"}
    assert {"S3-PUBLIC", "GCP-FW-OPEN", "AZ-STORAGE"} <= {f.rule for f in found}


def test_sample_expected_counts():
    got = rules_of(SAMPLE)
    assert got["SG-ADMIN-OPEN"] == 1 and got["IAM-WILDCARD"] == 1 and got["GHA-PRT"] == 1
    assert got["GHA-UNPINNED"] == 1 and got["GHA-SECRET-ECHO"] == 1 and got["GHA-NO-CACHE"] == 1
    assert got["DB-NO-BACKUP"] == 1 and got["DB-SINGLE-AZ"] == 1 and got["OBS-NO-ALERTS"] == 1
    assert got["DOCKER-ROOT"] == 1 and got["DOCKER-LATEST"] == 1 and got["DOCKER-CURL-SH"] == 1
    assert got["DOCKER-SECRET-ARG"] == 1 and got["K8S-PRIVILEGED"] == 1
    assert got["K8S-NO-LIMITS"] == 1 and got["K8S-NO-PROBE"] == 1


def test_clean_sample_has_no_findings():
    assert scan(CLEAN) == []


def test_pinned_workflow_and_cached_node_are_clean():
    wf = ("name: x\non: push\npermissions:\n  contents: read\njobs:\n  a:\n    steps:\n"
          f"      - uses: aquasecurity/trivy-action@{'e' * 40}\n"
          "      - uses: actions/setup-node@v4\n        with:\n          cache: npm\n")
    assert scan({".github/workflows/a.yml": wf}) == []


def test_secure_group_on_private_cidr_is_clean():
    tf = 'resource "aws_security_group" "x" {\n  ingress {\n    from_port = 22\n    cidr_blocks = ["10.0.0.0/8"]\n  }\n}\n'
    assert scan({"a.tf": tf}) == []


def test_web_port_open_is_not_flagged():
    tf = 'resource "aws_security_group" "x" {\n  ingress {\n    from_port = 443\n    cidr_blocks = ["0.0.0.0/0"]\n  }\n}\n'
    assert scan({"a.tf": tf}) == []


def test_numbers_come_from_price_table():
    f = next(f for f in scan(SAMPLE) if f.rule == "COST-OVERSIZED")
    assert f.usd_month == round((0.768 - 0.192) * 730, 2)
    ha = next(f for f in scan(SAMPLE) if f.rule == "DB-SINGLE-AZ")
    assert ha.usd_month == -round(0.171 * 730, 2)
    cache = next(f for f in scan(SAMPLE) if f.rule == "GHA-NO-CACHE")
    assert cache.minutes_week == 300.0


def test_every_fixable_fix_clears_its_finding_and_adds_none():
    s = Session(dict(SAMPLE), "t")
    guard = 0
    while True:
        fixable = [f for f in s.findings.values() if f.fix]
        if not fixable:
            break
        s.apply(fixable[0].id)
        guard += 1
        assert guard < 40
    assert guard >= 14
    left = {f.rule for f in s.findings.values()}
    assert left == {"DOCKER-CURL-SH", "DOCKER-SECRET-ARG"}
    assert scores(list(s.findings.values()))["overall"] > s.baseline["overall"]


def test_fix_output_is_correct_text():
    s = Session(dict(SAMPLE), "t")
    for f in list(s.findings.values()):
        if f.fix and f.rule in ("SG-ADMIN-OPEN", "GCP-FW-OPEN", "K8S-NO-PROBE"):
            s.apply(next(x.id for x in s.findings.values() if x.rule == f.rule))
    assert "0.0.0.0/0" not in s.files["infra/aws/main.tf"]
    assert "35.235.240.0/20" in s.files["infra/gcp/main.tf"]
    assert "readinessProbe:" in s.files["deploy/api.yaml"]
    assert s.diff().startswith("--- a/")


def test_unfixable_finding_is_refused():
    s = Session(dict(SAMPLE), "t")
    f = next(f for f in s.findings.values() if f.rule == "DOCKER-CURL-SH")
    with pytest.raises(AuditError) as e:
        s.apply(f.id)
    assert e.value.status == 409


def test_unknown_action_has_no_autofix():
    wf = "name: x\non: push\npermissions:\n  contents: read\njobs:\n  a:\n    steps:\n      - uses: acme/thing@v1\n"
    f = scan({".github/workflows/a.yml": wf})[0]
    assert f.rule == "GHA-UNPINNED" and f.fix is None


def test_pin_table_has_full_length_ids():
    assert all(len(v) == 40 for v in PIN.values())


def test_validate_rejects_bad_input():
    for bad in ({}, {"../x.tf": "a"}, {"notes.txt": "a"}, {"a.tf": 5}):
        with pytest.raises(AuditError):
            validate(bad)
    with pytest.raises(AuditError):
        validate({f"f{i}.tf": "" for i in range(13)})
    with pytest.raises(AuditError):
        validate({"a.tf": "x" * 300_000})


def test_plan_is_sorted_by_priority():
    s = Session(dict(SAMPLE), "t")
    pri = [f["priority"] for f in s.plan()]
    assert pri == sorted(pri, reverse=True)
