"""The four systems differ in what a red job means for the job after it. Each case was worked out by hand from the
documentation of the system, and says where the red result is lost."""

import pytest

from gatedesk.verdict import judge, read

GITHUB = """
on: {{push: {{branches: [main]}}}}
jobs:
  scan:
    runs-on: ubuntu-latest
    {job}
    steps:
      - {step}
  deploy:
    runs-on: ubuntu-latest
    {deploy}
    environment: production
    steps:
      - run: kubectl apply -f k8s/
"""
RED = "run: semgrep scan --error"


def github(job="", step=RED, deploy="needs: scan"):
    return GITHUB.format(job=job or "env: {}", step=step, deploy=deploy)


def cell(text, gate="code", **known):
    return judge(read(text, **known))[gate]


@pytest.mark.parametrize(("text", "status", "kind"), [
    (github(), "holds", None),
    (github(deploy="needs: []"), "leaks", "not_waited"),
    (github(job="continue-on-error: true"), "leaks", "job_continue"),
    (github(step=RED + "\n        continue-on-error: true"), "leaks", "step_continue"),
    # A condition without a status function keeps the built-in success()
    (github(deploy="needs: scan\n    if: github.ref == 'refs/heads/main'"), "holds", None),
    (github(deploy="needs: scan\n    if: always() && github.ref == 'refs/heads/main'"), "leaks", "condition"),
    (github(deploy="needs: scan\n    if: ${{ !cancelled() }}"), "leaks", "condition"),
    (github(deploy="needs: scan\n    if: always() && needs.scan.result == 'success'"), "holds", None),
    (github(deploy="needs: scan\n    if: always() && needs.scan.outputs.ok == 'yes'"), "unknown", None),
    (github(step="run: semgrep scan"), "leaks", "tool"),
    (github(step="run: semgrep scan --error | tee out.txt"), "leaks", "pipe"),
    (github(step="run: semgrep scan --error | tee out.txt\n        shell: bash"), "holds", None),
    (github(step="uses: github/codeql-action/analyze@v3"), "leaks", "tool"),
    (github(step="uses: ./.github/actions/scan"), "unknown", None),
    (github(step="run: make lint"), "missing", None),
    (github(job="if: github.event_name == 'pull_request'", deploy="needs: scan\n    if: always()"), "skipped", None),
])  # fmt: skip
def test_github(text, status, kind):
    found = cell(text)
    assert (found.status, found.worst.loss.kind if found.worst and found.worst.loss else None) == (status, kind)


def test_github_skipped_ancestor_skips_the_whole_chain():
    """scan fails, notes runs because of always(), and deploy still does not: success() looks at every ancestor."""
    text = github(deploy="needs: notes").replace("  deploy:", "  notes:\n    needs: scan\n    if: always()\n"
                                                 "    steps: [{run: echo hi}]\n  deploy:")  # fmt: skip
    assert cell(text).status == "holds"


def test_github_manual_run_with_a_switch_is_a_way_in():
    text = github(job="if: ${{ !inputs.skip }}", deploy="needs: scan\n    if: ${{ !failure() }}").replace(
        "on: {push: {branches: [main]}}", "on:\n  push: {branches: [main]}\n  workflow_dispatch:\n    inputs:\n"
        "      skip: {type: boolean, default: false}")  # fmt: skip
    found = cell(text)
    assert found.status == "leaks" or found.status == "skipped"
    by_route = {r.route.label: r.status for r in found.routes}
    assert by_route["manual run, skip = true"] == "skipped"
    assert by_route["manual run"] == "holds"


AZURE = """
trigger: [main]
stages:
  - stage: Scan
    jobs:
      - job: scan
        {job}
        steps:
          - {step}
  - stage: Prod
    {stage}
    jobs:
      - deployment: ship
        environment: production
        strategy: {{runOnce: {{deploy: {{steps: [{{script: kubectl apply -f k8s/}}]}}}}}}
"""


def azure(job="", step="script: semgrep scan --error", stage=""):
    return AZURE.format(job=job or "timeoutInMinutes: 5", step=step, stage=stage or "variables: {}")


@pytest.mark.parametrize(("text", "status", "kind"), [
    (azure(), "holds", None),
    # On Azure a condition of your own replaces succeeded(), so a red stage is ignored
    (azure(stage="condition: eq(variables['Build.SourceBranch'], 'refs/heads/main')"), "leaks", "condition"),
    (azure(stage="condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))"), "holds", None),
    (azure(stage="condition: succeededOrFailed()"), "leaks", "condition"),
    (azure(stage="condition: in(dependencies.Scan.result, 'Succeeded', 'SucceededWithIssues')"), "holds", None),
    (azure(stage="dependsOn: []"), "leaks", "not_waited"),
    (azure(job="continueOnError: true"), "leaks", "job_continue"),
    (azure(step="script: semgrep scan --error\n            continueOnError: true"), "leaks", "step_continue"),
    # A script step has no `set -e` on Azure: only the last command counts
    (azure(step="script: |\n              semgrep scan --error\n              echo done"), "leaks", "next"),
    (azure(step="script: |\n              set -e\n              semgrep scan --error\n              echo done"), "holds", None),
    (azure(step="task: SonarQubePublish@5"), "leaks", "tool"),
    (azure(step="template: scan.yml"), "unknown", None),
])  # fmt: skip
def test_azure(text, status, kind):
    found = cell(text)
    assert (found.status, found.worst.loss.kind if found.worst and found.worst.loss else None) == (status, kind)


def test_azure_template_expressions_are_filled_in_for_each_route():
    text = azure(step="${{ if ne(parameters.skipScan, true) }}:\n              - script: semgrep scan --error")
    text = "parameters:\n  - {name: skipScan, type: boolean, default: false}\n" + text
    by_route = {r.route.label: r.status for r in cell(text).routes}
    assert by_route["push to main"] == "holds"
    assert by_route["manual run, skipScan = true"] == "skipped"
    assert all(r.hops for r in cell(text).routes)


GITLAB = """
stages: [test, deploy]
scan:
  stage: {stage}
  script: [{script}]
  {job}
ship:
  stage: deploy
  script: [kubectl apply -f k8s/]
  environment: production
  {deploy}
"""


def gitlab(job="", script="semgrep scan --error", deploy="", stage="test"):
    return GITLAB.format(job=job or "tags: []", script=script, deploy=deploy or "tags: []", stage=stage)


@pytest.mark.parametrize(("text", "status", "kind"), [
    (gitlab(), "holds", None),
    (gitlab(job="allow_failure: true"), "leaks", "job_continue"),
    # The runner turns on pipefail, so the same line that leaks elsewhere holds here
    (gitlab(script="semgrep scan --error | tee out.txt"), "holds", None),
    (gitlab(script="semgrep scan --error || true"), "leaks", "or"),
    (gitlab(deploy="needs: []"), "leaks", "not_waited"),
    (gitlab(deploy="needs: [scan]"), "holds", None),
    (gitlab(deploy="when: always"), "leaks", "condition"),
    (gitlab(stage="deploy"), "leaks", "not_waited"),
    (gitlab(deploy="rules: [{if: $CI_COMMIT_BRANCH == 'main'}]"), "holds", None),
    (gitlab(deploy="rules: [{if: $CI_COMMIT_BRANCH == 'main', when: always}]"), "leaks", "condition"),
    (gitlab(job="rules: [{if: $CI_PIPELINE_SOURCE == 'merge_request_event'}]"), "skipped", None),
    (gitlab(job="allow_failure: {exit_codes: [1]}"), "unknown", None),
])  # fmt: skip
def test_gitlab(text, status, kind):
    found = cell(text)
    assert (found.status, found.worst.loss.kind if found.worst and found.worst.loss else None) == (status, kind)


@pytest.mark.parametrize(("extra", "status"), [
    ("when: manual", "leaks"),  # outside rules, a manual job may be skipped unless allow_failure says otherwise
    ("when: manual\n  allow_failure: false", "holds"),
    ("rules: [{when: manual}]", "holds"),  # inside rules the default is the other way round
    ("rules: [{when: manual, allow_failure: true}]", "leaks"),
])  # fmt: skip
def test_gitlab_manual_approval(extra, status):
    text = f"stages: [approve, deploy]\napprove:\n  stage: approve\n  script: [echo ok]\n  {extra}\n" + (
        "ship:\n  stage: deploy\n  script: [kubectl apply -f k8s/]\n  environment: production\n")
    assert cell(text, "approval").status == status


def test_gitlab_security_template_only_reports():
    found = cell("include:\n  - template: Jobs/SAST.gitlab-ci.yml\n" + gitlab(script="npm test"))
    assert (found.status, found.worst.loss.kind) == ("leaks", "tool")


JENKINS = """
pipeline {{
  agent any
  {options}
  stages {{
    stage('Scan') {{
      {when}
      steps {{
        {steps}
      }}
      {post}
    }}
    stage('Production') {{
      {deploy}
      steps {{ sh 'kubectl apply -f k8s/' }}
    }}
  }}
}}
"""


def jenkins(steps="sh 'semgrep scan --error'", when="", deploy="", options="", post=""):
    return JENKINS.format(steps=steps, when=when, deploy=deploy, options=options, post=post)


@pytest.mark.parametrize(("text", "gate", "status", "kind"), [
    (jenkins(), "code", "holds", None),
    (jenkins("sh 'semgrep scan --error | tee out.txt'"), "code", "leaks", "pipe"),
    (jenkins("sh '''\n semgrep scan --error\n echo done\n'''"), "code", "holds", None),
    # A shebang switches off the -e that Jenkins adds
    (jenkins("sh '''#!/bin/bash\n semgrep scan --error\n echo done\n'''"), "code", "leaks", "next"),
    (jenkins("sh(script: 'semgrep scan --error', returnStatus: true)"), "code", "leaks", "return_status"),
    (jenkins("script { def rc = sh(script: 'semgrep scan --error', returnStatus: true)\n"
             "if (rc != 0) { error 'findings' } }"), "code", "holds", None),
    # catchError marks the build red, and Jenkins runs the next stage anyway
    (jenkins("catchError(buildResult: 'FAILURE', stageResult: 'FAILURE') { sh 'semgrep scan --error' }"),
     "code", "leaks", "catch"),
    (jenkins("catchError(buildResult: 'FAILURE', stageResult: 'FAILURE') { sh 'semgrep scan --error' }",
             deploy="when { expression { currentBuild.currentResult == 'SUCCESS' } }"), "code", "holds", None),
    (jenkins("script { try { sh 'semgrep scan --error' } catch (e) { echo 'x' } }"), "code", "leaks", "catch"),
    (jenkins("script { try { sh 'semgrep scan --error' } catch (e) { echo 'x'; throw e } }"), "code", "holds", None),
    (jenkins(when="when { branch 'develop' }"), "code", "skipped", None),
    (jenkins("sh 'sonar-scanner'\n timeout(time: 5, unit: 'MINUTES') { waitForQualityGate abortPipeline: true }"),
     "code", "holds", None),
    (jenkins("sh 'sonar-scanner'"), "code", "leaks", "tool"),
    (jenkins("sh 'npm test || true'\n junit 'reports/*.xml'"), "tests", "leaks", "or"),
    (jenkins("sh 'npm test || true'\n junit 'reports/*.xml'", options="options { skipStagesAfterUnstable() }"),
     "tests", "holds", None),
    (jenkins("sh 'npm test || true'", post="post { always { junit 'reports/*.xml' } }",
             options="options { skipStagesAfterUnstable() }"), "tests", "holds", None),
    (jenkins("input message: 'Release?', submitter: 'leads'"), "approval", "holds", None),
    (jenkins("catchError { input 'Release?' }"), "approval", "leaks", "catch"),
    (jenkins("scanEverything()"), "code", "unknown", None),
])  # fmt: skip
def test_jenkins(text, gate, status, kind):
    found = cell(text, gate)
    assert (found.status, found.worst.loss.kind if found.worst and found.worst.loss else None) == (status, kind)


def test_an_approval_lives_outside_the_file():
    assert cell(github(), "approval").status == "leaks"
    assert cell(github(), "approval", protected=["production"]).status == "holds"
    assert cell(azure(), "approval", protected=["production"]).status == "holds"


def test_azure_manual_validation_that_resumes_on_timeout():
    step = "task: ManualValidation@1\n            inputs: {{notifyUsers: '', onTimeout: {}}}"
    assert cell(azure(step=step.format("resume")), "approval").status == "leaks"
    assert cell(azure(step=step.format("reject")), "approval").status == "holds"


def test_a_scan_after_the_deployment_is_too_late():
    text = "on: push\njobs:\n  all:\n    environment: production\n    steps:\n      - run: kubectl apply -f k8s/\n" \
           "      - run: semgrep scan --error\n"  # fmt: skip
    found = cell(text)
    assert (found.status, found.worst.loss.kind) == ("leaks", "too_late")


def test_a_scan_and_a_deployment_in_one_azure_script():
    text = "trigger: [main]\nsteps:\n  - script: |\n      semgrep scan --error\n      kubectl apply -f prod/\n"
    found = cell(text)
    assert (found.status, found.worst.loss.kind) == ("leaks", "next")
    assert cell(text.replace("  - script: |\n", "  - script: |\n      set -e\n")).status == "holds"


def test_one_gate_that_holds_is_enough():
    text = github().replace("      - run: semgrep", "      - run: semgrep scan || true\n      - run: semgrep")
    assert cell(text).status == "holds"


def test_a_file_without_a_production_deployment_is_not_called_safe():
    text = "on: push\njobs:\n  scan:\n    steps:\n      - run: semgrep scan --error\n"
    assert cell(text).status == "unknown"


@pytest.mark.parametrize("text", [
    "", "a: [", "just words", "on: push\njobs: 3", "stages: [test]\nx: 1", "node { sh 'x' }", "pipeline { stages { ",
    "on: push\njobs:\n  a: &a\n    b: *a\n    steps: []",
    "on: push\njobs:\n  a:\n    needs: b\n    steps: []\n  b:\n    needs: a\n    steps: []",
    "[" * 5000,
])  # fmt: skip
def test_files_that_cannot_be_read_say_so(text):
    from gatedesk.errors import ReadError

    with pytest.raises(ReadError):
        judge(read(text))


@pytest.mark.parametrize(("text", "status"), [
    # one of two production jobs waits for the scan, the other does not
    (github() + "  deploy-us:\n    environment: production\n    steps: [{run: cdk deploy}]\n", "leaks"),
    (github(deploy="needs: scan\n    if: success() || failure()"), "leaks"),
    # a rollback after a failure is not a release
    (github() + "  undo:\n    needs: deploy\n    if: failure()\n    environment: production\n"
     "    steps: [{run: kubectl rollout undo deployment/x}, {run: echo done}]\n", "holds"),
    (github(step="run: semgrep scan --error -o r.json || true\n      - run: python judge.py r.json"), "unknown"),
])  # fmt: skip
def test_more_than_one_job_can_touch_production(text, status):
    assert cell(text).status == status
