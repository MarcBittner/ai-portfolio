"""The seven workspaces of the sample. The expected answers were worked out by hand from the files."""

import copy
import json
import shlex
from datetime import UTC, datetime
from pathlib import Path

import pytest

from policy_rollout import sample
from policy_rollout.plan import BadPlan, read_plan
from policy_rollout.release import markdown, moved_blocks, release
from policy_rollout.rollout import check, holds

AT = datetime(2027, 1, 14, 16, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[1]
RIVER = "data-prod/river-gauges-prod/cluster-policies"
SOIL = "data-prod/soil-survey-prod/cluster-policies"
AIR = "data-prod/air-quality-prod/cluster-policies"
LAND = "data-prod/land-cover-prod/cluster-policies"
FINANCE = "shared-services/finance-prod/cluster-policies"


def run(decisions=None, spaces=None):
    got = check(spaces or sample.workspaces(), decisions or {}, AT, sample.inventory()["node_types"])
    return got, {u["unit"]: u for u in got["units"]}


def job(unit, name):
    return next(j for j in unit["jobs"] if j["name"] == name)


def test_the_plan_is_green_and_eleven_jobs_would_not_start():
    got, units = run()
    s = got["summary"]
    assert s["plan"] == {"add": 2, "change": 7, "destroy": 2}
    assert (s["jobs"], s["refused"], s["refused_in"], s["no_time"]) == (26, 11, 4, 1)
    # river 1 + 1 + 4, soil 1 + 1, air 24 + 96, finance 1, and the two monthly jobs are not due
    assert s["runs_in_a_day"] == 6 + 2 + 120 + 1
    assert s["first"] == "2027-01-14T16:05:00+00:00"
    assert (s["ships"], s["held"]) == (3, 4)


def test_the_test_workspace_hides_the_problem():
    _, units = run()
    assert units["data-nonprod/river-gauges-test/cluster-policies"]["live_refused"] == 0
    assert units[RIVER]["live_refused"] == 3


def test_statuses():
    _, units = run()
    river = units[RIVER]
    assert {j["name"]: j["status"] for j in river["jobs"]} == {
        "gauge-ingest-hourly": "passes",
        "flood-model-nightly": "refused",
        "daily-quality-report": "refused",
        "station-list-sync": "refused",
        "history-backfill": "refused",
        "weekly-archive": "passes",
        "gpu-image-labels": "untouched",
    }
    assert job(river, "history-backfill")["paused"]
    assert job(units[LAND], "old-tile-cleanup")["status"] == "already"
    assert units[LAND]["route"] == "as_is"
    assert job(units[SOIL], "field-form-export")["status"] == "unknown"


def fix(job_id, values, **more):
    return {"fixes": {str(job_id): {"values": {f"main|{k}": v for k, v in values.items()}, **more}}}


def test_a_fix_the_old_policy_refuses_cannot_go_first():
    _, units = run({RIVER: fix(2103, {"node_type_id": "r7gd.xlarge"}) | {"route": "fix_first"}})
    got = job(units[RIVER], "daily-quality-report")["fix"]
    assert got["state"] == "ready" and got["fits_old"] is False
    assert [x["path"] for x in got["old_refuses"]] == ["node_type_id"]
    assert got["saving"] == 36.0  # 300 node hours x (0.46 - 0.34)
    assert units[RIVER]["route"] == "hold"
    assert any("cannot be fixed first" in w for w in units[RIVER]["why_not"]["fix_first"])


def test_an_x86_library_blocks_the_suggestion():
    _, units = run()
    found = {f["path"]: f["suggest"] for f in job(units[RIVER], "flood-model-nightly")["findings"]}
    assert found["autoscale.max_workers"]["value"] == 16
    assert found["node_type_id"]["value"] is None
    assert "x86_64 only" in found["node_type_id"]["why"]


def test_the_override_widens_only_what_blocks_and_stops_no_job():
    _, units = run({RIVER: {"route": "override"}})
    river = units[RIVER]
    assert river["route"] == river["recommended"] == "override"
    rules = river["override"]["E1B2000000000021"]
    assert set(rules) == {"node_type_id", "autoscale.max_workers", "custom_tags.CostCenter"}
    assert rules["autoscale.max_workers"]["maxValue"] == 40
    assert {"i3.2xlarge", "r7gd.2xlarge"} <= set(rules["node_type_id"]["values"])
    # the other two changes ship today
    assert {r["path"] for r in river["rules"] if not r["wide"]} == {"spark_version", "aws_attributes.availability"}


def test_fix_first_needs_every_fix_a_look_and_the_old_policy():
    values = (
        fix(2202, {"autoscale.max_workers": "16"})["fixes"]
        | fix(2203, {"aws_attributes.availability": "SPOT_WITH_FALLBACK"})["fixes"]
    )
    _, units = run({SOIL: {"fixes": values, "route": "fix_first"}})
    assert units[SOIL]["route"] == "hold"
    assert units[SOIL]["why_not"]["fix_first"] == [
        "field-form-export cannot be judged from the files. Look at it and say so."
    ]
    _, units = run({SOIL: {"fixes": values, "route": "fix_first", "looked": ["2204"]}})
    assert units[SOIL]["route"] == "fix_first"
    assert job(units[SOIL], "lab-results-merge")["fix"]["fits_old"] is True


def test_a_bundle_job_waits_for_its_team():
    values = {"node_type_id": "m5d.2xlarge", "autoscale.max_workers": 16}
    _, units = run({RIVER: fix(2102, values)})
    assert any("has not merged" in w for w in units[RIVER]["why_not"]["fix_first"])
    _, units = run({RIVER: fix(2102, values, merged=True)})
    assert not any("has not merged" in w for w in units[RIVER]["why_not"]["fix_first"])
    notes = job(units[RIVER], "flood-model-nightly")["fix"]["notes"]
    assert notes == ["Less memory for each node: 32 GB instead of 61 GB."]


def test_a_typed_tag_is_checked():
    _, units = run({RIVER: fix(2104, {"custom_tags.CostCenter": "cc-2040"})})
    assert job(units[RIVER], "station-list-sync")["fix"]["state"] == "incomplete"
    _, units = run({RIVER: fix(2104, {"custom_tags.CostCenter": "CC-2040"})})
    assert job(units[RIVER], "station-list-sync")["fix"]["state"] == "ready"


def test_a_renamed_address_is_cured_by_moved_blocks_and_not_by_wider_rules():
    _, units = run({AIR: {"route": "override"}})
    assert units[AIR]["route"] == "hold" and units[AIR]["live_refused"] == 4
    kinds = [r["to"].split(".")[0] for r in units[AIR]["rename"]]
    assert kinds == ["databricks_cluster_policy", "databricks_permissions"]
    assert len(units[AIR]["rules"]) == 5  # one policy, not two
    _, units = run({AIR: {"moved": True}})
    assert units[AIR]["route"] == "as_is" and units[AIR]["live_refused"] == 0


def test_lost_access():
    _, units = run()
    assert units[FINANCE]["lost_access"] == ["finance-engineers"]
    assert job(units[FINANCE], "invoice-loader")["status"] == "passes"
    _, units = run({FINANCE: {"keep_access": True}})
    assert units[FINANCE]["route"] == "as_is" and units[FINANCE]["lost_access"] == ["finance-engineers"]


def test_membership():
    groups = {"a": ["b"], "b": ["me"], "admins": ["boss"]}
    assert holds([{"group_name": "a"}], "me", groups) is True  # through a nested group
    assert holds([{"group_name": "a"}], "you", groups) is False
    assert holds([{"group_name": "elsewhere"}], "me", groups) is None
    assert holds([], "boss", groups) is True
    assert holds([{"service_principal_name": "me"}], "me", {}) is True


def test_a_fixed_size_job_slips_past_the_worker_limit():
    _, units = run()
    assert len(units[RIVER]["gaps"]) == 1 and "weekly-archive keeps 24 workers" in units[RIVER]["gaps"][0]


def test_policy_replaced_or_unreadable_holds():
    spaces = [w for w in sample.workspaces() if w.unit == RIVER]
    change = spaces[0].plan["resource_changes"][0]["change"]
    change["actions"], change["replace_paths"] = ["delete", "create"], [["policy_family_id"]]
    _, units = run(spaces=spaces)
    assert units[RIVER]["live_refused"] == 5
    assert "because policy_family_id changes" in job(units[RIVER], "gauge-ingest-hourly")["findings"][0]["reason"]
    change["actions"], change["after_unknown"] = ["update"], {"definition": True}
    _, units = run(spaces=spaces)
    assert units[RIVER]["counts"]["unknown"] == 6 and units[RIVER]["route"] == "hold"


def test_an_unrelated_delete_needs_a_look():
    spaces = [w for w in sample.workspaces() if w.unit == LAND]
    extra = {"address": "aws_s3_bucket.logs", "type": "aws_s3_bucket", "mode": "managed"}
    spaces[0].plan["resource_changes"].append(extra | {"change": {"actions": ["delete"], "before": {}, "after": None}})
    _, units = run(spaces=spaces)
    assert units[LAND]["route"] == "hold"
    _, units = run({LAND: {"looked": ["other"]}}, spaces)
    assert units[LAND]["route"] == "as_is"


@pytest.mark.parametrize(
    "raw",
    [None, [], {}, {"resource_changes": [], "format_version": "2.0"},
     {"resource_changes": [], "format_version": "1.2", "errored": True},
     {"resource_changes": [{"change": None}], "format_version": "1.2"},
     {"resource_changes": [{"change": {"actions": ["explode"]}}], "format_version": "1.2"}],
)  # fmt: skip
def test_bad_plans_are_refused(raw):
    with pytest.raises(BadPlan):
        read_plan(raw)


def test_one_bad_plan_does_not_hide_the_others():
    spaces = sample.workspaces()
    spaces[0].plan = {}
    got, units = run(spaces=spaces)
    assert len(units) == 6 and len(got["errors"]) == 1 and got["summary"]["held"] == 5


def test_sample_plans_match_the_terragrunt_files():
    shared = json.loads((ROOT / "infra/live/_shared/jobs-policy.json").read_text())
    for ws in sample.workspaces():
        own = ROOT / "infra/live" / ws.unit / "jobs-policy.override.json"
        want = shared | (json.loads(own.read_text()) if own.exists() else {})
        after = [p.after for p in read_plan(ws.plan).policies if p.action in ("update", "create")]
        assert after == [want]


REPLANNED = {RIVER: {"route": "override"}, AIR: {"moved": True}, FINANCE: {"keep_access": True}}


def test_the_second_plan_is_clean():
    """tests/replanned holds what Terraform planned after the edits of the release plan were made in the code."""
    data = copy.deepcopy(sample.inventory())
    data["workspaces"] = {k: v for k, v in data["workspaces"].items() if k in REPLANNED}
    got, units = run(spaces=sample.workspaces(ROOT / "tests/replanned", data))
    assert got["summary"]["refused"] == 0 and got["summary"]["held"] == 0
    assert got["summary"]["plan"] == {"add": 0, "change": 3, "destroy": 0}


def test_release_plan():
    decisions = {RIVER: {"route": "override"}, AIR: {"moved": True}, FINANCE: {"keep_access": True}}
    got, units = run(decisions)
    steps = release(got["units"], got["errors"])
    assert [s["title"] for s in steps] == [
        "Change the code, plan again, check again",
        "Apply",
        "After the apply, close the override",
        "Tell the owners of paused jobs",
        "Not in this release",
    ]
    waves = steps[1]["items"]
    assert [w["title"] for w in waves] == ["Test workspaces: 2", "Production: 4"]
    assert SOIL not in waves[1]["code"] and RIVER in waves[1]["code"]
    text = markdown(steps)
    assert "moved {" in text and "flood-model-nightly" in text
    assert moved_blocks(units[AIR]["rename"]) in steps[0]["items"][1]["code"]


def test_commands_quote_what_a_file_can_contain():
    spaces = [w for w in sample.workspaces() if w.unit == LAND]
    spaces[0].unit = "x; rm -rf ~ #"
    got, _ = run(spaces=spaces)
    assert "--queue-include-dir 'x; rm -rf ~ #'" in markdown(release(got["units"], []))


def test_a_cluster_inside_a_task_is_patched_in_its_task():
    spaces = [w for w in sample.workspaces() if w.unit == SOIL]
    settings = spaces[0].jobs[1]["settings"]
    spec = settings.pop("job_clusters")[0]["new_cluster"]
    settings["tasks"][0].pop("job_cluster_key")
    settings["tasks"][0]["new_cluster"] = spec
    fixes = {"2202": {"values": {"task:main|autoscale.max_workers": 16}}}
    got, units = run({SOIL: {"fixes": fixes}}, spaces)
    patch = job(units[SOIL], "lab-results-merge")["fix"]["patch"]
    assert list(patch) == ["tasks"]
    assert patch["tasks"][0]["new_cluster"]["autoscale"] == {"min_workers": 4, "max_workers": 16}
    assert patch["tasks"][0]["notebook_task"] == settings["tasks"][0]["notebook_task"]
    assert spec["autoscale"]["max_workers"] == 32  # the visitor's own file is not changed


def test_the_job_command_has_the_job_number_in_the_json_only():
    """The Databricks CLI stops with an error when --json comes together with a job number as an argument."""
    got, _ = run({RIVER: fix(2103, {"node_type_id": "r7gd.xlarge"}) | {"route": "override"}})
    steps = release(got["units"], got["errors"])
    code = next(i["code"] for s in steps for i in s["items"] if "daily-quality-report" in i["title"])
    words = shlex.split(code)
    assert words[:6] == ["databricks", "jobs", "update", "--profile", "river-gauges-prod", "--json"]
    assert len(words) == 7
    body = json.loads(words[6])
    assert body["job_id"] == 2103
    assert body["new_settings"]["job_clusters"][0]["new_cluster"]["node_type_id"] == "r7gd.xlarge"


def test_moved_blocks_do_not_hide_a_group_that_the_same_plan_takes_away():
    spaces = [w for w in sample.workspaces() if w.unit == AIR]
    made = next(
        r["change"] for r in spaces[0].plan["resource_changes"]
        if r["type"] == "databricks_permissions" and r["change"]["actions"] == ["create"]
    )  # fmt: skip
    made["after"]["access_control"][0]["group_name"] = "finance-engineers"
    spaces[0].groups["finance-engineers"] = []
    _, units = run({AIR: {"moved": True}}, spaces)
    assert units[AIR]["live_refused"] == 4 and units[AIR]["route"] == "hold"
    assert units[AIR]["lost_access"] == ["job-runners"]
    _, units = run({AIR: {"moved": True, "keep_access": True}}, spaces)
    assert units[AIR]["live_refused"] == 0 and units[AIR]["route"] == "as_is"
    made["after_unknown"]["access_control"] = [{"group_name": True}]
    _, units = run({AIR: {"moved": True}}, spaces)
    assert units[AIR]["counts"]["unknown"] == 4 and units[AIR]["route"] == "hold"


def test_a_job_list_that_does_not_say_who_runs_the_job_is_not_a_pass():
    """`databricks jobs list` names the creator, and a job can run as somebody else."""
    spaces = [w for w in sample.workspaces() if w.unit in (FINANCE, RIVER)]
    for space in spaces:
        for j in space.jobs:
            del j["run_as_user_name"]
    _, units = run(spaces=spaces)
    assert units[FINANCE]["counts"]["unknown"] == 3 and units[FINANCE]["route"] == "hold"
    assert "who the job runs as" in units[FINANCE]["jobs"][0]["findings"][0]["reason"]
    assert units[RIVER]["counts"]["unknown"] == 0  # its plan changes no access
