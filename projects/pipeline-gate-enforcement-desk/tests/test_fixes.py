"""A change is offered only when reading the changed file proves that the gate holds on every way in."""

from pathlib import Path

import pytest

from gatedesk.fixes import propose
from gatedesk.verdict import judge, read

SAMPLE = Path(__file__).parent.parent / "src/gatedesk/sample"


def sample(name):
    return next(SAMPLE.glob(f"{name}.*")).read_text()


@pytest.mark.parametrize(("name", "gate", "added", "removed"), [
    ("claims-api", "vulnerability", ["set -o pipefail"], []),
    ("member-portal", "code", [], ["continue-on-error: true"]),
    ("member-portal", "vulnerability", ["needs: [build, test, code-scan, image-scan]"], []),
    ("eligibility-feed", "tests", ["and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))"], []),
    ("provider-directory", "vulnerability", ["set -eo pipefail"], []),
    ("provider-directory", "approval", ["onTimeout: reject"], ["onTimeout: resume"]),
    ("provider-directory", "code", [], ["${{ if eq(parameters.skipCodeScan, false) }}:"]),
    ("payment-runs", "tests", ["sh './mvnw -B verify'"], ["|| true"]),
    ("payment-runs", "code", ["-Dsonar.qualitygate.wait=true"], []),
    ("payment-runs", "vulnerability", [], ["catchError"]),
    ("document-intake", "vulnerability", [], ["not { branch 'hotfix/*' }"]),
    ("quote-engine", "approval", ["allow_failure: false"], []),
    ("notification-hub", "tests", ["image-scan, unit-tests]"], []),
    ("notification-hub", "vulnerability", [], ["allow_failure: true"]),
])  # fmt: skip
def test_the_change_makes_the_gate_hold_and_breaks_no_other(name, gate, added, removed):
    text = sample(name)
    found = propose(text, gate, {"protected": ["aks-production"]})
    assert found.text and found.kind == "edit"
    for piece in added:
        assert piece not in text and piece in found.text
    for piece in removed:
        assert piece in text and piece not in found.text
    before = judge(read(text, protected=["aks-production"]))
    after = judge(read(found.text, protected=["aks-production"]))
    assert after[gate].status == "holds"
    for other in before:
        if before[other].status == "holds":
            assert after[other].status == "holds"
    assert after[gate].routes[0].route.label == "push to main"


def test_two_leaks_in_one_step_need_two_changes():
    text = sample("claims-api").replace("--exit-code 1 --severity CRITICAL ", "")
    found = propose(text, "vulnerability", {})
    assert len(found.edits) == 2
    assert "--exit-code 1" in found.text and "pipefail" in found.text


def test_what_cannot_be_fixed_in_the_file_is_said():
    found = propose(sample("member-portal"), "approval", {})
    assert (found.kind, found.text) == ("setting", None)
    assert "portal-production" in found.reason
    found = propose(sample("quote-engine"), "code", {})
    assert (found.kind, found.text) == ("by_hand", None)
    found = propose("on: push\njobs:\n  deploy:\n    steps:\n      - run: kubectl apply -f prod/\n", "tests", {})
    assert (found.kind, found.text) == ("missing", None)


@pytest.mark.parametrize("line", [
    'sh "semgrep scan --error | tee out.txt"',
    "sh(script: 'semgrep scan --error | tee out.txt', label: 'scan')",
    "sh '''\n          semgrep scan --error | tee out.txt\n        '''",
    "sh '''#!/bin/bash\n          semgrep scan --error | tee out.txt\n        '''",
    "sh 'semgrep scan --error || true'",
    "warnError('scan') {\n          sh 'semgrep scan --error'\n        }",
])  # fmt: skip
def test_jenkins_strings_of_every_kind(line):
    text = f"""pipeline {{
  agent any
  stages {{
    stage('Scan') {{
      steps {{
        {line}
      }}
    }}
    stage('Production') {{
      steps {{ sh 'kubectl apply -f k8s/' }}
    }}
  }}
}}
"""
    assert judge(read(text))["code"].status == "leaks"
    found = propose(text, "code", {})
    assert found.kind == "edit", found.reason
    assert judge(read(found.text))["code"].status == "holds"


@pytest.mark.parametrize("step", [
    "- run: semgrep scan --error | tee out.txt",
    '- run: "semgrep scan --error | tee out.txt"',
    "- name: Scan\n        run: |\n          semgrep scan --error | tee out.txt\n          echo done",
    "- run: >-\n          semgrep scan --error\n          | tee out.txt",
    "- run: semgrep scan",
    "- uses: aquasecurity/trivy-action@0.28.0\n        with:\n          image-ref: x",
    "- uses: aquasecurity/trivy-action@0.28.0",
    "- uses: aquasecurity/trivy-action@0.28.0\n        with: {image-ref: x}",
])  # fmt: skip
def test_github_steps_of_every_kind(step):
    gate = "vulnerability" if "trivy" in step else "code"
    text = f"""on: push
jobs:
  scan:
    steps:
      {step}
  deploy:
    needs: [scan]
    steps:
      - run: kubectl apply -f prod/
"""
    assert judge(read(text))[gate].status == "leaks"
    found = propose(text, gate, {})
    if found.kind == "edit":
        assert judge(read(found.text))[gate].status == "holds"
    else:
        assert found.text is None and "{image-ref" in step
