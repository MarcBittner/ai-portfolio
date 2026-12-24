"""Hand edits that look harmless: each one changes what the pipeline does, so none may be cleared."""

import pytest
import yaml
from fastapi.testclient import TestClient

from releasecutover import convert, sample
from releasecutover.api import app

client = TestClient(app, raise_server_exceptions=False)
CHECKS = convert.environment_checks(sample.RELEASE)


def cut_over(edit=lambda doc: None, checks=CHECKS):
    doc = yaml.safe_load(convert.to_yaml(sample.RELEASE, controls=True))
    edit(doc)
    return client.post("/api/cutover", json={"yaml": yaml.safe_dump(doc, sort_keys=False), "environments": checks})


def stage(doc, n):
    return doc["stages"][n]


def job(doc, n=2):
    return stage(doc, n)["jobs"][0]


def step(doc, n=2):
    return job(doc, n)["strategy"]["runOnce"]["deploy"]["steps"][0]


def build(doc):
    return doc["resources"]["pipelines"][0]


def test_the_generated_file_is_cleared():
    assert cut_over().status_code == 200


def test_the_generated_file_says_which_build_it_deploys():
    doc = yaml.safe_load(convert.to_yaml(sample.RELEASE, controls=False))
    assert doc["trigger"] == "none"
    assert build(doc)["source"] == "billing-api-build"
    assert step(doc)["inputs"]["package"].startswith(f"$(Pipeline.Workspace)/{build(doc)['pipeline']}/")


@pytest.mark.parametrize("edit", [
    lambda d: step(d).update(enabled=False),
    lambda d: step(d).update(continueOnError=True),
    lambda d: step(d).update(condition="failed()"),
    lambda d: job(d).update(condition="false"),
    lambda d: job(d, 0).update(variables=[{"group": "billing-prod-secrets"}]),
    lambda d: job(d)["strategy"]["runOnce"].update(on={"failure": {"steps": []}}),
    lambda d: stage(d, 2).update(trigger="manual"),
    lambda d: d.update(schedules=[{"cron": "0 0 * * *"}]),
    lambda d: build(d)["trigger"]["branches"].update(exclude=["main"]),
    lambda d: build(d).pop("trigger"),
    lambda d: d.update(variables=[{"group": "billing-common"}, {"name": "slot", "value": "x"}]),
    lambda d: step(d).update(inputs=["a"]),
    lambda d: d.update(trigger={"branches": 3}),
    lambda d: d.update(resources=[1]),
    lambda d: d["stages"].append(stage(d, 2)),
    lambda d: stage(d, 0).update(jobs=[{"job": "a", "steps": [step(d, 0)]}]),
], ids=range(16))
def test_an_unread_setting_is_refused_by_name(edit):
    answer = cut_over(edit)
    assert answer.status_code == 422, answer.text
    assert len(answer.json()["detail"]) > 20


@pytest.mark.parametrize(("edit", "row"), [
    (lambda d: build(d)["trigger"].update(branches={"include": ["*"]}), "What starts a release"),
    (lambda d: build(d).update(source="billing-web-build"), "What starts a release"),
    (lambda d: d.pop("resources"), "What starts a release"),
    (lambda d: d.pop("trigger"), "What starts a release"),
    (lambda d: stage(d, 1).update(condition="eq(variables['Build.SourceBranch'], 'refs/heads/main')"),
     "The Dev deployment fails"),
    (lambda d: step(d)["inputs"].update(appName="billing-api-qa"), "Which tasks each stage runs"),
])
def test_a_changed_behaviour_is_refused_and_named(edit, row):
    answer = cut_over(edit)
    assert answer.status_code == 409
    assert row in answer.json()["differences"]


def test_a_changed_input_is_named_in_the_row():
    rows = {r["id"]: r for r in cut_over(lambda d: step(d)["inputs"].update(appName="x")).json()["rows"]}
    assert "appName" in rows["tasks"]["new"]["Prod"]


@pytest.mark.parametrize("approval", [
    {"approvers": ["Intern"]}, {"approvers": []}, {"timeoutMinutes": 1}, {"timeoutMinutes": 5000},
])
def test_weaker_approvals_are_not_the_same(approval):
    prod = CHECKS["billing-prod"]
    checks = {**CHECKS, "billing-prod": {**prod, "approval": {**prod["approval"], **approval}}}
    assert cut_over(checks=checks).status_code == 409


def test_a_stage_does_not_run_past_an_approval_that_is_still_open():
    checks = {**CHECKS, "billing-qa": {**CHECKS["billing-qa"], "approval": CHECKS["billing-prod"]["approval"]}}
    edit = lambda d: stage(d, 2).update(condition="always()")
    rows = {r["id"]: r for r in cut_over(edit, checks).json()["rows"]}
    assert rows["main"]["new"]["Prod"] == "not started"


@pytest.mark.parametrize("text", [
    convert.to_yaml(sample.RELEASE, controls=True) + "stages: []\n",
    "a: &a [x, x]\nb: *a\n", "a: 2026-99-99", "[" * 5000, "? [a]\n: b", "\x00", "stages:\n- *x",
])
def test_yaml_with_repeats_aliases_or_junk_gets_a_plain_answer(text):
    answer = client.post("/api/rehearse", json={"yaml": text, "environments": {}})
    assert answer.status_code == 422 and answer.json()["detail"]


def test_a_repeated_key_is_named():
    text = convert.to_yaml(sample.RELEASE, controls=True) + "trigger: none\n"
    assert "trigger" in client.post("/api/rehearse", json={"yaml": text}).json()["detail"]


def test_the_old_release_stops_starting_before_the_new_file_is_merged():
    steps = cut_over().json()["record"]
    turned_off = next(i for i, s in enumerate(steps) if "continuous deployment trigger" in s)
    merged = next(i for i, s in enumerate(steps) if s.startswith("Merge"))
    assert turned_off < merged
    assert "redeploy" in steps[-1]


def test_too_much_input_is_refused_in_plain_words():
    assert "20,000" in client.post("/api/rehearse", json={"yaml": "x" * 20_001}).json()["detail"]
    assert client.post("/api/rehearse", content=b"x" * 200_000).status_code == 413
    assert client.post("/api/rehearse", content=(b"x" * 1000 for _ in range(200))).status_code in (411, 413)


def test_a_wrong_address_leads_back_to_the_page():
    answer = client.get("/nowhere", follow_redirects=False)
    assert answer.status_code == 307 and answer.headers["location"] == "/"
    assert client.get("/api/nowhere").status_code == 404


@pytest.mark.parametrize("edit", [
    lambda d: stage(d, 1).update(variables=[{"group": "billing-common, billing-qa"}]) or d.update(variables=[]),
    lambda d: job(d, 1)["strategy"]["runOnce"]["deploy"].update(
        steps=[{**step(d, 1), "task": "AzureWebApp@1, PowerShell@2"}]),
    lambda d: build(d).update(trigger=["feature/*, main"]),
    lambda d: d.update(variables=[{}]),
], ids=range(4))
def test_one_name_cannot_pass_for_two(edit):
    assert cut_over(edit).status_code == 422


def test_the_steps_name_only_the_environments_that_need_checks():
    first = cut_over().json()["record"][0]
    assert "billing-qa and billing-prod" in first and "billing-dev" not in first
