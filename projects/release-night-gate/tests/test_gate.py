import subprocess

import pytest
from fastapi.testclient import TestClient

from nightgate.api import app
from nightgate.samples import SAMPLES

web = TestClient(app)


def check(release):
    return web.post("/api/check", json=release)


def rules(body):
    return {f["rule"] for f in body["findings"] if f["level"] == "block"}


def test_the_blocked_release_is_a_no_go_for_each_planted_reason():
    body = check(SAMPLES["blocked"]).json()
    assert body["verdict"] == "NO-GO"
    assert rules(body) == {"test-failed", "scan-critical", "tf-destroy-data", "tf-open-admin-port", "k8s-image-tag"}


def test_the_repaired_release_may_go_and_the_expired_waiver_does_not_count():
    assert check(SAMPLES["repaired"]).json()["verdict"] == "GO WITH WARNINGS"
    late = dict(SAMPLES["repaired"], date="2027-06-01")
    assert rules(check(late).json()) == {"scan-critical"}


def test_a_missing_input_is_never_a_go():
    body = check(dict(SAMPLES["repaired"], junit="")).json()
    assert body["verdict"] == "NO-GO"
    assert rules(body) == {"input-missing"}


@pytest.mark.parametrize(
    "field,text",
    [("plan", "{"), ("plan", "[]"), ("scan", '{"Results": [1]}'), ("k8s", "a: [b"), ("k8s", "a: &x 1\nb: *x\n"),
     ("junit", '<!DOCTYPE a [<!ENTITY b "c">]><a/>'), ("job", "3"), ("plan", "[" * 50000)],
)
def test_bad_input_names_the_field(field, text):
    r = check(dict(SAMPLES["repaired"], **{field: text}))
    assert r.status_code == 422
    assert r.json()["field"] == field


def run(script):
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})


def test_the_runbook_of_a_no_go_stops_before_it_changes_anything():
    script = check(SAMPLES["blocked"]).json()["runbook"]
    r = run(script)
    assert r.returncode == 1 and "NO-GO" in r.stderr
    assert "kubectl apply" not in script


def test_the_runbook_of_a_go_is_valid_bash_with_apply_and_undo():
    script = check(SAMPLES["repaired"]).json()["runbook"]
    assert subprocess.run(["bash", "-n"], input=script, text=True).returncode == 0
    assert "terraform apply" in script and "rollout undo deployment/parcel-api" in script


def test_names_from_the_input_are_quoted_in_the_runbook():
    evil = SAMPLES["repaired"]["k8s"].replace("name: parcel-api\n", "name: 'x; touch /tmp/pwned'\n", 1)
    r = check(dict(SAMPLES["repaired"], k8s=evil))
    assert r.status_code == 422 and r.json()["field"] == "k8s"


def test_page_and_health():
    page = web.get("/").text
    assert "synthetic" in page and "Start the tour" in page
    assert web.get("/health").json() == {"ok": True}
