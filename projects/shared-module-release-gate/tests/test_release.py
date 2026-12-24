"""The decision rules, on cases small enough to work out by hand."""

import json

import pytest

from modulegate import release, sample, versions
from modulegate.plan import InputError, Module

DB = 'resource "aws_db_instance" "%s" {\n  identifier = "orders"\n  storage_encrypted = %s\n}\n'


def workspace(name="orders", rule="~> 1.0", extra="", kind="aws_db_instance", rname="this", key=None, **attributes):
    attributes = {"id": "db-1", "identifier": "orders", "storage_encrypted": True,
                  "final_snapshot_identifier": "orders-final", **attributes}
    instance = {"attributes": attributes} | ({} if key is None else {"index_key": key})
    return {
        "name": name,
        "main": f'module "db" {{\n  source  = "x"\n  version = "{rule}"\n}}\n{extra}',
        "state": json.dumps({"version": 4, "resources": [
            {"module": "module.db", "mode": "managed", "type": kind, "name": rname, "instances": [instance]}]}),
    }


def check(current, candidate, *spaces, version="1.1.0"):
    return release.check({"main.tf": current}, {"main.tf": candidate}, "1.0.0", version, list(spaces))


# ---- the sample release, step by step


def with_moves(s, r):
    s["candidate"]["moved.tf"] = r["fix"]["module"]
    for w in s["workspaces"]:
        w["main"] += "\n" + r["fix"]["workspaces"].get(w["name"], "")


def run(s, version):
    return release.check(s["current"], s["candidate"], "3.2.0", version, s["workspaces"], "postgres")


def test_the_sample_from_do_not_publish_to_publish_with_one_hold():
    s = sample.load()
    r = run(s, "3.3.0")
    assert r["decision"]["status"] == "stop" and len(r["decision"]["blocked"]) == 6
    assert [w["waiting"] for w in r["workspaces"]] == [0] * 8
    # 8 databases, 8 security groups and 3 replicas are deleted, and 8 firewall rules replaced.
    assert (r["fix"]["destroys_before"], r["fix"]["destroys_after"]) == (27, 1)
    assert (r["fix"]["module_count"], r["fix"]["workspace_count"]) == (2, 3)

    with_moves(s, r)
    r = run(s, "3.3.0")
    assert r["decision"]["status"] == "stop"
    assert r["decision"]["blocked"] == ["identity-prod", "ledger-prod", "telemetry-prod"]
    assert [o["status"] for o in r["options"]] == ["stop", "stop", "hold"]

    r = run(s, "4.0.0")
    assert (r["decision"]["status"], r["decision"]["auto"], r["decision"]["held"]) == (
        "hold", ["ci-runners"], ["ledger-prod"])
    ledger = next(w for w in r["workspaces"] if w["name"] == "ledger-prod")
    assert ledger["changes"][0]["attrs"][0]["name"] == "storage_encrypted"
    assert "snapshot with encryption" in ledger["changes"][0]["advice"]
    assert "**ledger-prod** (Finance systems): do not raise the version yet. With 4.0.0: The database is deleted." in r["notes"]
    assert "**identity-prod** (Identity): raise the version and add 2 moved blocks in the same change." in r["notes"]


def test_the_way_back_needs_reversed_moves():
    s = sample.load()
    with_moves(s, run(s, "3.3.0"))
    back = run(s, "4.0.0")["way_back"]
    # Seven safe workspaces: 7 databases, 7 groups, 7 rules and 3 replicas.
    assert (back["checked"], back["destroys"], back["after"]) == (7, 24, 0)
    assert back["version"] == "3.2.1"
    assert "from = aws_db_instance.primary\n  to   = aws_db_instance.this" in back["module"]
    assert sorted(back["own"]) == ["identity-prod", "telemetry-prod"]


# ---- what happens to the data


@pytest.mark.parametrize(("settings", "level", "words"), [
    ({"deletion_protection": True}, "stops", "refuse"),
    ({"skip_final_snapshot": True}, "lost", "no final snapshot"),
    ({}, "lost", "orders-final"),
    ({"final_snapshot_identifier": None}, "stops", "has no name"),
    ({"replicate_source_db": "other"}, "outage", "replica"),
])
def test_a_deleted_database_is_judged_by_its_live_settings(settings, level, words):
    r = check(DB % ("this", "true"), 'resource "aws_kms_key" "k" {}\n', workspace(**settings))
    assert r["workspaces"][0]["level"] == level
    assert words in r["workspaces"][0]["changes"][0]["outcome"]


def test_a_deleted_firewall_rule_cuts_clients_off():
    rule = 'resource "aws_vpc_security_group_ingress_rule" "r" {\n  cidr_ipv4 = "10.0.0.0/8"\n}\n'
    r = check(rule, 'resource "aws_kms_key" "k" {}\n',
              workspace(kind="aws_vpc_security_group_ingress_rule", rname="r", cidr_ipv4="10.0.0.0/8"))
    assert r["workspaces"][0]["level"] == "outage" and r["decision"]["status"] == "stop"


def test_a_type_nobody_described_is_not_called_safe():
    r = check('resource "acme_vault" "a" {}\n', 'resource "aws_kms_key" "k" {}\n',
              workspace(kind="acme_vault", rname="a"))
    assert r["workspaces"][0]["level"] == "unknown" and r["decision"]["status"] == "stop"


def test_a_setting_with_no_recorded_effect_needs_a_real_plan():
    old = DB % ("this", "true")
    new = old.replace("}", '  character_set_name = "utf8"\n}')
    r = check(old, new, workspace(character_set_name="latin1"))
    assert r["workspaces"][0]["changes"][0]["action"] == "unknown" and r["decision"]["status"] == "stop"


def test_a_value_the_tool_cannot_compute_is_fine_only_when_the_release_leaves_it_alone():
    old = DB % ("this", "true") + 'locals {\n  n = md5("a")\n}\n'
    same = old.replace("}", "  db_name = local.n\n}", 1)
    assert check(same, same, workspace(db_name="0cc"))["workspaces"][0]["level"] == "ok"
    other = same.replace('md5("a")', 'md5("b")')
    r = check(same, other, workspace(db_name="0cc"))
    assert r["workspaces"][0]["level"] == "unknown"
    assert "md5()" in r["workspaces"][0]["changes"][0]["attrs"][0]["why"]


def test_secrets_in_the_state_are_not_repeated():
    old = DB % ("this", "true")
    new = old.replace("}", '  password = "new-one"\n}')
    text = json.dumps(check(old, new, workspace(password="hunter2")))
    assert "hunter2" not in text and "new-one" not in text and "(sensitive)" in text


# ---- moved blocks


def test_two_objects_with_the_same_look_are_left_to_a_person():
    old = "".join(f'resource "aws_sqs_queue" "{n}" {{\n  visibility_timeout_seconds = 30\n}}\n' for n in "ab")
    new = "".join(f'resource "aws_sqs_queue" "{n}" {{\n  visibility_timeout_seconds = 30\n}}\n' for n in "cd")
    w = workspace()
    w["state"] = json.dumps({"version": 4, "resources": [
        {"module": "module.db", "mode": "managed", "type": "aws_sqs_queue", "name": n,
         "instances": [{"attributes": {"id": n, "name": n, "visibility_timeout_seconds": 30}}]} for n in "ab"]})
    fix = check(old, new, w)["fix"]
    assert fix["module"] == "" and fix["workspaces"] == {} and fix["by_hand"] == []


def test_a_new_name_is_a_question_and_not_a_move():
    r = check(DB % ("this", "true"), (DB % ("main", "true")).replace("orders", "orders-v2"), workspace())
    assert r["fix"]["module"] == ""
    assert r["fix"]["by_hand"] == [
        "orders: aws_db_instance.this may have become aws_db_instance.main, but their settings differ"]


def test_a_rename_that_also_adds_count_gets_a_move_that_works():
    new = (DB % ("main", "true")).replace("identifier", "count = 1\n  identifier")
    r = check(DB % ("this", "true"), new, workspace())
    assert "to   = aws_db_instance.main[0]" in r["fix"]["module"] and r["fix"]["destroys_after"] == 0


def test_a_move_onto_a_counted_resource_still_deletes():
    new = (DB % ("main", "true")).replace("identifier", "count = 1\n  identifier")
    new += "moved {\n  from = aws_db_instance.this\n  to   = aws_db_instance.main\n}\n"
    r = check(DB % ("this", "true"), new, workspace())
    assert r["workspaces"][0]["level"] == "lost"
    # and the repair chains onto the move that is already there
    assert "from = aws_db_instance.main\n  to   = aws_db_instance.main[0]" in r["fix"]["module"]
    assert r["fix"]["destroys_after"] == 0


# ---- who takes the version


@pytest.mark.parametrize(("rule", "version", "taken"), [
    ("~> 3.2", "3.9.0", True), ("~> 3.2", "4.0.0", False), ("~> 3.2", "3.1.9", False),
    ("~> 3.2.0", "3.2.9", True), ("~> 3.2.0", "3.3.0", False),
    ("~> 3", "4.0.0", True),  # one number holds nothing: checked with Terraform's own required_version
    (">= 3.0, < 4.0", "3.3.0", True), (">= 3.0, < 4.0", "4.0.0", False),
    ("3.2.0", "3.3.0", False), ("= 3.3.0", "3.3.0", True), ("!= 3.3.0", "3.3.0", False), ("3.2", "3.2.0", True),
])
def test_version_rules(rule, version, taken):
    assert versions.accepts(rule, versions.parse(version)) is taken


def test_no_rule_takes_everything_and_a_git_ref_takes_nothing():
    assert versions.pickup("x", None, (9, 0, 0))[0] == "auto"
    assert versions.pickup("git::https://x/y.git?ref=v1", None, (9, 0, 0))[0] == "manual"


def test_the_same_damage_is_a_hold_when_the_rule_keeps_it_away():
    old, new = DB % ("this", "true"), DB % ("this", "false")
    assert check(old, new, workspace(rule="~> 1.0"))["decision"]["status"] == "stop"
    assert check(old, new, workspace(rule="1.0.0"))["decision"]["status"] == "hold"
    assert check(old, new, workspace(rule="~> 1.0"), version="2.0.0")["decision"]["status"] == "hold"


def test_a_contract_change_needs_a_major_version_even_if_no_listed_workspace_breaks():
    old = 'variable "size" {\n  default = 1\n}\n' + DB % ("this", "true")
    new = DB % ("this", "true")
    r = check(old, new, workspace())
    assert r["contract"] == ["input size was removed"] and r["decision"]["status"] == "stop"
    assert check(old, new, workspace(), version="2.0.0")["decision"]["status"] == "go"


def test_a_plan_that_fails_blocks_and_says_so():
    new = 'variable "owner" {\n  type = string\n}\n' + DB % ("this", "true")
    r = check(DB % ("this", "true"), new, workspace())
    assert r["workspaces"][0]["level"] == "fails" and "owner" in r["workspaces"][0]["headline"]


def test_versions_must_go_up():
    with pytest.raises(versions.BadVersion):
        check(DB % ("this", "true"), DB % ("this", "true"), version="1.0.0")


# ---- what the tool cannot judge must not come out as safe

SAFE = DB % ("this", "true")
GUARD = 'lifecycle {\n  %s {\n    condition = %s\n    error_message = "No."\n  }\n}\n  identifier'


@pytest.mark.parametrize("new", [
    SAFE + 'terraform {\n  required_version = ">= 9.0"\n}\n',
    SAFE + 'provider "aws" {\n  region = "eu-west-1"\n}\n',
    SAFE.replace("identifier", "provider = aws.west\n  identifier"),
    SAFE + 'resource "aws_sqs_queue" "q" {\n  provider = aws.west\n  name = "q"\n}\n',
    SAFE.replace("identifier", GUARD % ("precondition", 'md5("a") == "b"')),
    SAFE.replace("identifier", GUARD % ("postcondition", "self.storage_encrypted")),
    SAFE + 'output "o" {\n  value = md5("a")\n}\n',
])
def test_a_change_the_tool_does_not_work_out_stops_the_release(new):
    r = check(SAFE, new, workspace())
    assert (r["workspaces"][0]["level"], r["decision"]["status"]) == ("unknown", "stop")
    assert check(new, new, workspace())["workspaces"][0]["level"] == "ok", "the release does not touch it"


def test_the_sample_with_a_forgotten_output_does_not_go_out():
    s = sample.load()
    with_moves(s, run(s, "3.3.0"))
    s["candidate"]["outputs.tf"] = s["current"]["outputs.tf"]
    r = run(s, "4.0.0")
    assert {w["level"] for w in r["workspaces"]} == {"fails"} and r["decision"]["status"] == "stop"
    assert "outputs.tf line 1" in r["workspaces"][0]["errors"][0]["detail"]
    assert "aws_db_instance.this" in r["workspaces"][0]["errors"][0]["detail"]


def test_names_that_are_declared_or_bound_are_not_errors():
    extra = """data "aws_region" "here" {}
locals {
  zone = data.aws_region.here.name
  tags = { for k, v in { a = { b = 1 } } : k => v.b }
}
resource "aws_security_group" "g" {
  name = "g"
  dynamic "ingress" {
    for_each = [{ port = 1 }]
    content {
      from_port = ingress.value.port
    }
  }
}
"""
    assert Module({"main.tf": extra}).undeclared == []
    assert len(Module({"main.tf": extra.replace("aws_region.here", "aws_region.there")}).undeclared) == 1


def test_no_workspace_means_no_answer():
    d = check(SAFE, SAFE)["decision"]
    assert d["status"] == "stop" and "No workspace" in d["reasons"][0]


# ---- the way back is only offered when it is one


def test_going_back_from_a_new_resource_does_not_promise_moved_blocks():
    r = check(SAFE, SAFE + 'resource "aws_sqs_queue" "q" {\n  name = "q"\n}\n', workspace())
    assert (r["way_back"]["destroys"], r["way_back"]["module"]) == (1, "")
    assert "would destroy 1 object." in r["notes"] and "reversed" not in r["notes"]


def test_going_back_names_the_workspace_that_can_no_longer_plan():
    w = workspace()
    w["main"] = w["main"].replace("version =", "size = 2\n  version =")
    r = check(SAFE, 'variable "size" {\n  default = 1\n}\n' + SAFE, w)
    assert r["way_back"]["fails"] == ["orders"] and r["way_back"]["destroys"] == 0
    assert "orders cannot plan with 1.0.0" in r["notes"]


# ---- reading


def test_errors_name_the_file_and_the_line():
    with pytest.raises(Exception, match=r"candidate main.tf line 2: expected a value"):
        check(DB % ("this", "true"), 'resource "a" "b" {\n  x = \n}\n')


def test_unreadable_workspaces_do_not_stop_the_others():
    broken = {**workspace("broken"), "state": "{}"}
    other = {**workspace("other"), "state": json.dumps({"resources": [
        {"module": "module.web", "type": "a", "name": "b", "instances": [{"attributes": {}}]}]})}
    r = check(DB % ("this", "true"), DB % ("this", "true"), broken, other, workspace())
    assert [w["level"] for w in r["workspaces"]] == ["unknown", "unknown", "ok"]
    assert "module.web" in r["workspaces"][1]["problem"]
    assert r["decision"]["blocked"] == ["broken", "other"]


def test_show_json_is_read_too():
    w = workspace()
    w["state"] = json.dumps({"values": {"root_module": {"child_modules": [{"address": "module.db", "resources": [
        {"mode": "managed", "type": "aws_db_instance", "name": "this", "values": {
            "id": "db-1", "identifier": "orders", "storage_encrypted": True}}]}]}}})
    assert check(DB % ("this", "true"), DB % ("this", "true"), w)["workspaces"][0]["level"] == "ok"


def test_a_nested_module_is_refused_not_skipped():
    m = Module({"main.tf": 'module "x" {\n  source = "./x"\n}\n' + DB % ("this", "true")})
    assert "another module" in m.limits[0]
    r = check(DB % ("this", "true"), 'module "x" {\n  source = "./x"\n}\n' + DB % ("this", "true"), workspace())
    assert r["workspaces"][0]["level"] == "unknown"


def test_an_empty_candidate_is_refused():
    with pytest.raises(InputError):
        check(DB % ("this", "true"), "")
