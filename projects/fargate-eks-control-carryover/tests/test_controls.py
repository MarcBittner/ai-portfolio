"""Expected answers worked out by hand from the sample files, then one edit at a time."""

import pytest

from carryover import fixes
from carryover.controls import assess
from carryover.parse import InputError


def run(files, **edits):
    f = dict(files)
    for key, (old, new) in edits.items():
        assert old in f[key], old
        f[key] = f[key].replace(old, new)
    return assess(f["task"], f["tf"], f["k8s"])


def results(report):
    return {c["id"]: c["result"] for c in report["controls"]}


def links(report):
    return {c["id"]: c["eks"] for c in report["connections"]}


def apply(files, *ids):
    out = None
    for i in ids:
        out = fixes.apply_rest(files) if i == "rest" else fixes.apply(files, i)
        files = out["files"]
    return out


def test_sample_by_hand(files):
    r = run(files)
    assert r["verdict"] == "stop"
    got = results(r)
    assert {k for k, v in got.items() if v == "lost"} == {"imds", "ingress", "egress", "logs", "fips", "image"}
    assert {k for k, v in got.items() if v == "changed"} == {"isolation"}
    assert {k for k, v in got.items() if v == "unknown"} == {"disk", "patching"}
    assert {k for k, v in got.items() if v == "new_ok"} == {"api-audit", "api-public"}
    assert {k for k, v in links(r).items() if v == "blocked"} == {"db-intake", "sts", "ec2"}


def test_citations_point_at_the_deciding_line(files):
    r = run(files)
    by = {c["id"]: c for c in r["controls"]}
    line = files["tf"].split("\n")[by["imds"]["eks"]["cites"][0]["line"] - 1]
    assert "http_put_response_hop_limit = 2" in line
    assert "doc-intake:2.14" in files["k8s"].split("\n")[by["image"]["eks"]["cites"][0]["line"] - 1]
    assert "readonlyRootFilesystem" in files["task"].split("\n")[by["rootfs"]["fargate"]["cites"][0]["line"] - 1]


def test_policy_that_nothing_enforces_does_not_count(files):
    assert results(run(files))["ingress"] == "lost"
    on = run(files, tf=('addon_name   = "vpc-cni"',
                        'addon_name   = "vpc-cni"\n  configuration_values = jsonencode({ enableNetworkPolicy = "true" })'))
    assert results(on)["ingress"] == "carried"
    assert results(on)["egress"] == "lost"


def test_security_group_route_breaks_dns_and_probe_then_recovers(files):
    one = apply(files, "sgp")
    assert results(one["report"])["egress"] == results(one["report"])["ingress"] == "carried"
    assert links(one["report"])["db-intake"] == "open"
    assert links(one["report"])["dns"] == links(one["report"])["probe"] == "blocked"
    two = apply(one["files"], "dns")
    assert links(two["report"])["dns"] == "open"
    assert results(two["report"])["egress"] == "carried"
    done = apply(two["files"], "probe", "rest")
    # Every fix is in, but no file shows who patches the nodes. That is a signature, not an all-clear.
    assert done["report"]["verdict"] == "accept"
    assert {k for k, v in results(done["report"]).items() if v in ("lost", "new_gap", "unknown")} == {"patching"}
    follows = done["files"]["tf"].replace('  ami_type       = "AL2023_x86_64_STANDARD"', """  ami_type       = "AL2023_x86_64_STANDARD"
  release_version = nonsensitive(data.aws_ssm_parameter.node_release.value)""")
    r = assess(done["files"]["task"], follows, done["files"]["k8s"])
    assert results(r)["patching"] == "changed" and r["verdict"] == "ready"
    assert set(links(done["report"]).values()) == {"open"}


def test_policy_route_cannot_name_s3_and_opens_the_database(files):
    one = apply(files, "netpol")
    got = links(one["report"])
    assert got["dns"] == got["svc-s3"] == got["db-intake"] == "blocked"
    assert got["probe"] == "open"
    done = apply(one["files"], "dns", "dbnode", "rest")
    assert links(done["report"])["db-intake"] == "open"
    assert results(done["report"])["db"] == "lost"
    assert links(done["report"])["svc-s3"] == "blocked"
    assert done["report"]["verdict"] == "stop"
    # Ranges typed in by hand cannot be proven complete from these files.
    k8s = done["files"]["k8s"].replace("            cidr: 10.20.30.0/24",
                                      "            cidr: 10.20.30.0/24\n        - ipBlock:\n            cidr: 52.92.0.0/16")
    r = assess(done["files"]["task"], done["files"]["tf"], k8s)
    assert links(r)["svc-s3"] == "unknown"
    assert results(r)["egress"] == "lost"


def test_small_burstable_nodes_cannot_carry_pod_groups(files):
    done = apply(files, "sgp")["files"]
    r = run(done, tf=("m6i.xlarge", "t3.large"))
    assert results(r)["egress"] == "lost"
    with pytest.raises(InputError, match="t3.large"):
        fixes.apply({**files, "tf": files["tf"].replace("m6i.xlarge", "t3.large")}, "sgp")


@pytest.mark.parametrize("key,old,new,control,expected", [
    ("k8s", "arn:aws-us-gov:iam::123456789012:role/doc-intake-pod", "arn:aws:iam::123456789012:role/doc-intake-pod", "role", "lost"),
    ("tf", "system:serviceaccount:intake:doc-intake", "system:serviceaccount:intake:*", "role", "lost"),
    ("tf", "system:serviceaccount:intake:doc-intake", "system:serviceaccount:default:doc-intake", "role", "lost"),
    ("tf", 'http_put_response_hop_limit = 2', "http_put_response_hop_limit = 1", "imds", "carried"),
    ("tf", 'http_put_response_hop_limit = 2', "", "imds", "unknown"),
    ("k8s", "      serviceAccountName: doc-intake", "      hostNetwork: true\n      serviceAccountName: doc-intake", "isolation", "lost"),
    ("k8s", 'drop: ["ALL"]', 'drop: ["NET_RAW"]', "isolation", "lost"),
    ("k8s", "readOnlyRootFilesystem: true", "readOnlyRootFilesystem: false", "rootfs", "lost"),
    ("task", '"readonlyRootFilesystem": true', '"readonlyRootFilesystem": false', "rootfs", "improved"),
    ("tf", "endpoint_public_access  = false", "", "api-public", "new_gap"),
    ("tf", '["api", "audit", "authenticator"]', '["api"]', "api-audit", "new_gap"),
    ("tf", 'name              = "/aws/containerinsights/analytics-platform/application"\n  retention_in_days = 400',
     'name              = "/aws/containerinsights/analytics-platform/application"\n  retention_in_days = 30', "retention", "lost"),
    ("k8s", "            - name: INTAKE_BUCKET\n              value: doc-intake-raw",
     "            - name: DB_PASSWORD\n              value: hunter2", "secrets", "lost"),
    ("tf", 'platform_version = "1.4.0"', 'platform_version = "1.3.0"', "disk", "unknown"),
])
def test_one_edit_changes_one_answer(files, key, old, new, control, expected):
    assert results(run(files, **{key: (old, new)}))[control] == expected


def test_wider_role_than_the_task_had(files):
    tf = files["tf"] + '''
resource "aws_iam_role_policy_attachment" "extra" {
  role       = aws_iam_role.pod.name
  policy_arn = "arn:aws-us-gov:iam::aws:policy/AdministratorAccess"
}
'''
    r = assess(files["task"], tf, files["k8s"])
    row = next(c for c in r["controls"] if c["id"] == "role")
    assert row["result"] == "lost" and "AdministratorAccess" in row["eks"]["why"]


def test_separate_rule_resources_count_like_inline_ones(files):
    tf = files["tf"].replace('''  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.task.id]
  }''', "") + '''
resource "aws_vpc_security_group_ingress_rule" "db" {
  security_group_id            = aws_security_group.db.id
  referenced_security_group_id = aws_security_group.node.id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}
'''
    r = assess(files["task"], tf, files["k8s"])
    assert results(r)["db"] == "lost"


def test_every_offered_fix_closes_its_own_row(files):
    f = {**files, "tf": files["tf"].replace('["api", "audit", "authenticator"]', '["api"]').replace(
        "endpoint_public_access  = false", "endpoint_public_access  = true"),
        "k8s": files["k8s"].replace("            readOnlyRootFilesystem: true\n", "").replace(
            "allowPrivilegeEscalation: false", "allowPrivilegeEscalation: true")}
    report = assess(f["task"], f["tf"], f["k8s"])
    tried = 0
    for c in report["controls"]:
        for fix in c["fixes"]:
            after = results(fixes.apply(f, fix)["report"])[c["id"]]
            assert after not in ("lost", "new_gap", "unknown") or (fix, c["id"]) in (), (fix, c["id"])
            tried += 1
    assert tried >= 11
    for c in report["connections"]:
        for fix in c["fixes"]:
            assert links(fixes.apply(f, fix)["report"])[c["id"]] == "open", fix


def test_fix_keeps_every_other_line(files):
    out = fixes.apply(files, "imds")
    old, new = files["tf"].split("\n"), out["files"]["tf"].split("\n")
    assert [i + 1 for i, (a, b) in enumerate(zip(old, new, strict=True)) if a != b] == out["changed"]["tf"]
    assert len(out["changed"]["tf"]) == 1


def test_applying_twice_says_so(files):
    once = fixes.apply(files, "imds")["files"]
    with pytest.raises(InputError, match="already in place"):
        fixes.apply(once, "imds")
    with pytest.raises(InputError):
        fixes.apply(fixes.apply(files, "sgp")["files"], "sgp")


SUBJECT = '"system:serviceaccount:intake:doc-intake"'
OPEN_RULE = '''    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]'''
AURORA_RULE = '''    description = "Aurora"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = [aws_subnet.data.cidr_block]'''


def row(report, id_):
    return next(c for c in report["controls"] if c["id"] == id_)


def test_a_second_trusted_service_account_is_named(files):
    r = run(files, tf=(SUBJECT, f'[{SUBJECT}, "system:serviceaccount:batch:nightly"]'))
    assert row(r, "role")["result"] == "lost" and "batch:nightly" in row(r, "role")["eks"]["why"]


def test_role_that_the_files_do_not_settle_is_not_guessed(files):
    start = files["tf"].index("  assume_role_policy", files["tf"].index('resource "aws_iam_role" "pod"'))
    end = files["tf"].index("\n  })\n", start) + 6
    tf = files["tf"][:start] + "  assume_role_policy = data.aws_iam_policy_document.pod.json\n" + files["tf"][end:]
    assert results(assess(files["task"], tf, files["k8s"]))["role"] == "unknown"
    assert results(run(files, tf=('name = "doc-intake-task"\n  assume', 'name = "other"\n  assume')))["role"] == "unknown"


def test_equal_inline_policies_are_not_a_wider_role(files):
    def inline(role, action):
        return f'''
resource "aws_iam_role_policy" "{role}_x" {{
  role   = aws_iam_role.{role}.name
  policy = jsonencode({{ Statement = [{{ Effect = "Allow", Action = "{action}", Resource = "*" }}] }})
}}
'''
    same = files["tf"] + inline("task", "s3:ListBucket") + inline("pod", "s3:ListBucket")
    assert results(assess(files["task"], same, files["k8s"]))["role"] == "carried"
    wider = files["tf"] + inline("task", "s3:ListBucket") + inline("pod", "s3:*")
    assert results(assess(files["task"], wider, files["k8s"]))["role"] == "lost"


def test_a_rule_open_to_everyone_is_not_better_after_the_move(files):
    f = {**files, "tf": files["tf"].replace(AURORA_RULE, OPEN_RULE)}
    assert f != files
    for route in ("sgp", "netpol"):
        assert results(fixes.apply(f, route)["report"])["egress"] == "already_open", route
    closed = fixes.apply(f, "netpol")["files"]
    closed["k8s"] = closed["k8s"].replace("cidr: 0.0.0.0/0", "cidr: 10.20.40.0/24")
    assert results(assess(closed["task"], closed["tf"], closed["k8s"]))["egress"] == "improved"


def test_unknown_fargate_side_never_reads_as_open_before(files):
    start = files["tf"].index("  network_configuration {")
    end = files["tf"].index("\n  }\n", start) + 5
    r = assess(files["task"], files["tf"][:start] + files["tf"][end:], files["k8s"])
    assert results(r)["egress"] == results(r)["ingress"] == "unknown"


def test_volume_without_an_encryption_setting_is_not_settled(files):
    assert results(run(files, tf=("      volume_size = 100", "      volume_size = 100\n      encrypted   = false")))["disk"] == "lost"


def test_database_that_admits_another_group_was_open_before(files):
    r = run(files, tf=("    security_groups = [aws_security_group.task.id]", "    security_groups = [aws_security_group.task.id, aws_security_group.alb.id]"))
    assert results(r)["db"] == "already_open"


def test_mounted_secret_needs_the_pod_role_to_read_it(files):
    assert links(run(files))["secret"] == "open"
    start = files["tf"].index('resource "aws_iam_role_policy_attachment" "pod_secret"')
    without = files["tf"][:start] + files["tf"][files["tf"].index("\n}", start) + 2:]
    r = assess(files["task"], without, files["k8s"])
    assert links(r)["secret"] == "blocked" and "secretsmanager:GetSecretValue" in next(
        c for c in r["connections"] if c["id"] == "secret")["why"]


def test_plan_sentence_waits_until_the_database_admits_the_pod(files):
    assert row(run(files), "db")["sentence"] == ""
    assert row(apply(files, "sgp")["report"], "db")["sentence"]
