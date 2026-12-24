"""The sample release, worked out by hand on paper before the planner was written.

Release 2.41.0 adds feedback.channel (NOT NULL, no default), renames staff.unit_name, deletes a secret the old
worker reads, and brings a route that app 5.3.0 calls (20,400 of 204,000 calls = 10%).
"""
import re

import pytest

from rollbackpath.bundle import read, sample_files
from rollbackpath.plan import advise
from rollbackpath.rehearse import run


def edit(path, old, new, files=None):
    files = files or sample_files()
    assert old in files[path]
    return files | {path: files[path].replace(old, new)}


def option(advice, key):
    return next(o for o in advice["options"] if o["key"] == key)


def texts(rehearsal, level="broken"):
    return [p["text"] for s in rehearsal["steps"] for p in s["problems"] if p["level"] == level]


def step(rehearsal, kind):
    return next(s for s in rehearsal["steps"] if s["kind"] == kind)


@pytest.fixture(scope="module")
def advice():
    return advise(read(sample_files()))


def test_pressing_rollback_is_refused_and_would_break_the_old_release(advice):
    o = option(advice, "press")
    assert o["verdict"] == "breaks"
    api, worker = o["rehearsal"]["steps"]
    said = [p["text"] for p in api["problems"]]
    assert "rollback cannot be initiated when auto-sync is enabled" in said
    assert "Field 'channel' doesn't have a default value" in said
    assert "Unknown column 'unit_name' in 'field list'" in said
    assert any("10% of app calls" in t for t in said)
    assert not any("migration directory" in t for t in said)  # argocd app rollback skips hooks
    said = [p["text"] for p in worker["problems"] if p["new"]]
    assert any("push-gateway-key" in t for t in said) and "Unknown column 's.unit_name' in 'field list'" in said


def test_reverting_in_git_runs_the_old_migration_job_which_refuses_to_start(advice):
    o = option(advice, "revert")
    assert o["verdict"] == "breaks"
    said = texts(o["rehearsal"])
    assert any("The migration directory is corrupt, the following files are missing: "
               "20261112_0142_feedback_channel.js" in t for t in said)
    assert "rollback cannot be initiated when auto-sync is enabled" not in said


def test_down_migration_breaks_the_running_release_and_loses_data(advice):
    o = option(advice, "down")
    assert o["verdict"] == "breaks"
    ddl = step(o["rehearsal"], "ddl")
    said = [p["text"] for p in ddl["problems"]]
    assert any("feedback.channel" in t and "lost" in t for t in said)
    assert any("in_review" in t for t in said)
    assert any("blocks writes" in t and "4 min" in t for t in said)  # 9,200 MB at 2,400 MB a minute
    # insert, batch, review, list, profile, unit edit, and the worker's digest query
    assert len({(p["service"], p["where"]) for p in ddl["problems"] if p["release"] == "current"}) == 7


def test_repair_first_is_clean_at_every_step_and_is_the_advice(advice):
    o = option(advice, "repair")
    r = o["rehearsal"]
    assert [s["kind"] for s in r["steps"]] == ["flag_off", "autosync_off", "restore", "ddl", "start", "start",
                                               "git_revert", "autosync_on"]
    assert texts(r) == [] and o["verdict"] == "works"
    assert o["minutes"] == 1 + 1 + 1 + 1 + 4 + 3
    assert advice["recommended"] == "repair"
    sql = step(r, "ddl")["sql"]
    assert "ALTER COLUMN channel SET DEFAULT 'unknown', ALGORITHM=INSTANT" in sql
    assert "ADD COLUMN unit_name VARCHAR(80) GENERATED ALWAYS AS (unit_label) VIRTUAL, ALGORITHM=INSTANT" in sql
    assert any("in_review" in t for t in texts(r, "look"))


@pytest.mark.parametrize(("kind", "says"), [
    ("ddl", "Field 'channel' doesn't have a default value"),
    ("restore", "push-gateway-key"),
    ("flag_off", "10% of app calls"),
    ("autosync_off", "rollback cannot be initiated when auto-sync is enabled"),
    ("git_revert", "deploys the bad release again"),
])
def test_leaving_a_step_out_shows_what_it_was_for(advice, kind, says):
    steps = [s | {"skip": s["kind"] == kind} for s in option(advice, "repair")["steps"]]
    r = run(read(sample_files()), steps)
    assert not r["safe"] and any(says in t for t in texts(r))


def test_order_matters(advice):
    steps = list(option(advice, "repair")["steps"])
    at = next(i for i, s in enumerate(steps) if s["kind"] == "ddl")
    steps.append(steps.pop(at))
    assert not run(read(sample_files()), steps)["safe"]


def test_renaming_the_column_back_breaks_the_release_that_still_runs(advice):
    steps = [dict(s) for s in option(advice, "repair")["steps"]]
    ddl = next(s for s in steps if s["kind"] == "ddl")
    ddl["sql"] = re.sub(r"ALTER TABLE staff.*?;", "ALTER TABLE staff RENAME COLUMN unit_label TO unit_name;",
                        ddl["sql"], flags=re.DOTALL)
    r = run(read(sample_files()), steps)
    assert "Unknown column 'unit_label' in 'field list'" in [p["text"] for p in step(r, "ddl")["problems"]]


def test_a_quick_hotfix_beats_the_repair():
    assert advise(read(sample_files(), {"hotfix_minutes": 10}))["recommended"] == "forward"
    assert advise(read(sample_files(), {"hotfix_minutes": 12}))["recommended"] == "repair"


def test_a_failure_behind_a_flag_needs_no_rollback():
    a = advise(read(sample_files(), {"failing": "POST /v2/feedback/batch"}))
    assert a["recommended"] == "flag" and option(a, "flag")["minutes"] == 1
    off = edit("flags.json", '"offline_batch", "on": true', '"offline_batch", "on": false')
    a = advise(read(off, {"failing": "POST /v2/feedback/batch"}))
    assert not any(o["key"] == "flag" for o in a["options"])


def test_a_flag_the_app_does_not_read_cannot_stop_the_app():
    a = advise(read(edit("flags.json", '["api", "mobile"]', '["api"]')))
    assert option(a, "repair")["verdict"] == "breaks" and a["recommended"] == "forward"


def test_a_secret_without_recovery_window_is_gone():
    files = edit("terraform/plan.json", '-Xk2pQa",\n          "name": "push-gateway-key",\n          '
                 '"recovery_window_in_days": 7', '-Xk2pQa",\n          "name": "push-gateway-key",\n          '
                 '"recovery_window_in_days": 0')
    a = advise(read(files))
    assert option(a, "repair")["verdict"] == "breaks" and a["recommended"] == "forward"


def test_old_image_expired_from_the_registry_must_be_built_again():
    files = edit("ecr/images.json", '"digest-worker", "imageTags": ["2.40.3"]', '"digest-worker", "imageTags": ["x"]')
    o = option(advise(read(files)), "repair")
    assert o["verdict"] == "works" and o["minutes"] == 11 + 12


def test_inactive_task_definition_is_registered_again():
    files = edit("ecs/worker.previous.json", '"ACTIVE"', '"INACTIVE"')
    a = advise(read(files))
    assert any("INACTIVE" in t for t in texts(option(a, "press")["rehearsal"]))
    assert option(a, "repair")["verdict"] == "works" and option(a, "repair")["minutes"] == 12


def test_without_strict_mode_the_old_insert_is_silent_not_safe():
    a = advise(read(sample_files(), {"strict_sql": False}))
    press = option(a, "press")["rehearsal"]
    assert "Field 'channel' doesn't have a default value" not in texts(press)
    assert any("channel" in t and "without an error" in t for t in texts(press, "look"))


def test_an_expand_only_migration_makes_rollback_the_advice():
    files = sample_files() | {
        "db/migration.up.sql": "ALTER TABLE feedback ADD COLUMN channel VARCHAR(20) NULL;",
        "db/queries.current.sql": sample_files()["db/queries.previous.sql"], "mobile/calls.csv": "app_version,route,calls_24h\n",
        "terraform/plan.json": '{"resource_changes": []}'}
    files = edit("argocd/application.yaml", "    automated:\n      prune: true\n      selfHeal: true\n",
                 "    syncOptions: []\n", files)
    a = advise(read(files))
    assert option(a, "press")["verdict"] == "works" and a["recommended"] == "press"
    assert option(a, "press")["minutes"] == 7


MIGRATIONS = {
    # the old release writes the renamed column, so a read-only copy cannot help
    "old_writes_renamed": ("ALTER TABLE feedback RENAME COLUMN rating TO score", None),
    "dropped": ("ALTER TABLE staff DROP COLUMN unit_name", None),
    "foreign_key": (
        """ALTER TABLE feedback ADD COLUMN unit_id BIGINT UNSIGNED NOT NULL,
           ADD CONSTRAINT fk_unit FOREIGN KEY (unit_id) REFERENCES staff (id)""",
        "MODIFY COLUMN unit_id BIGINT UNSIGNED NULL, ALGORITHM=INPLACE"),
    "enum_value_removed": (
        "ALTER TABLE feedback MODIFY COLUMN status ENUM('new','shared') NOT NULL DEFAULT 'new'",
        "MODIFY COLUMN status ENUM('new','shared','hidden') NOT NULL DEFAULT 'new', ALGORITHM=INSTANT"),
    "default_removed": (
        "ALTER TABLE feedback ALTER COLUMN status DROP DEFAULT, ADD COLUMN size INT NOT NULL",
        "ALTER COLUMN size SET DEFAULT 0, ALGORITHM=INSTANT"),
    "table_dropped": ("DROP TABLE digest_runs", None),
}


@pytest.mark.parametrize("name", MIGRATIONS)
def test_repairs_are_found_only_where_they_are_honest(name):
    up, expected = MIGRATIONS[name]
    files = sample_files() | {"db/migration.up.sql": up, "db/queries.current.sql": "SELECT 1;",
                              "mobile/calls.csv": "app_version,route,calls_24h\n"}
    a = advise(read(files))
    o = option(a, "repair")
    if expected is None:
        assert o["verdict"] == "breaks" and a["recommended"] == "forward"
    else:
        assert o["verdict"] == "works"
        assert expected in step(o["rehearsal"], "ddl")["sql"]


def test_a_missing_or_broken_file_is_never_a_pass():
    files = sample_files()
    del files["ecr/images.json"]
    files["terraform/plan.json"] = "{not json"
    files["db/queries.previous.sql"] += ";\nWITH x AS (SELECT 1) SELECT * FROM x;"
    a = advise(read(files))
    layers = {c["layer"]: c["state"] for c in a["coverage"]}
    assert layers["Container images"] == "missing" and layers["Infrastructure plan"] == "unreadable"
    assert layers["Statements of the old release"] == "partly"
    assert option(a, "repair")["verdict"] == "works, not all checked"


def forgotten_rename():
    """The new code expects staff.unit_label and media, but the migration only added the channel column."""
    return sample_files() | {
        "db/migration.up.sql": "ALTER TABLE feedback ADD COLUMN channel VARCHAR(20) NULL;"}


def test_what_already_fails_is_not_blamed_on_the_rollback_that_cures_it():
    a = advise(read(forgotten_rename()))
    # profile, unit edit, review (value not in the enum) and the worker's digest
    assert len(a["before"]) == 4
    o = option(a, "repair")
    assert o["verdict"] == "works" and a["recommended"] == "repair"
    assert all(p["before"] for s in o["rehearsal"]["steps"] for p in s["problems"] if p["level"] == "broken")


def test_a_flag_that_leaves_other_errors_standing_is_not_the_answer():
    a = advise(read(forgotten_rename(), {"failing": "POST /v2/feedback/batch"}))
    flag = option(a, "flag")
    assert flag["verdict"] == "breaks" and "4" in flag["reason"]
    assert a["recommended"] == "repair"


def test_the_revert_needs_a_new_image_because_the_old_one_lacks_the_migration_file(advice):
    r = option(advice, "repair")["rehearsal"]
    revert = step(r, "git_revert")
    assert "image" in revert["title"] and "not at 2.40.3" in revert["command"]
    assert revert["minutes"] == 1 + 12  # merge, then an image build
    assert r["total_minutes"] == 11 + 13 + 1


def test_a_revert_without_a_migration_job_needs_no_new_image():
    files = sample_files()
    files["k8s/previous.yaml"] = files["k8s/previous.yaml"].split("---\n")[1]
    revert = step(option(advise(read(files)), "repair")["rehearsal"], "git_revert")
    assert "image" not in revert["title"] and revert["minutes"] == 1


def test_a_replaced_resource_is_named_as_not_checked():
    files = edit("terraform/plan.json", '"actions": ["delete"]', '"actions": ["delete", "create"]')
    a = advise(read(files))
    plan = next(c for c in a["coverage"] if c["path"] == "terraform/plan.json")
    assert plan["state"] == "partly" and "aws_secretsmanager_secret.push_gateway_key" in plan["note"]
    assert option(a, "repair")["verdict"] == "works, not all checked"
