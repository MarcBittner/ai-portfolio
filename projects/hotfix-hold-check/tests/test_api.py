from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from fixhold import samples
from fixhold.main import app
from fixhold.policy import check, read_policy

client = TestClient(app, raise_server_exceptions=False)
FIELDS = ("fix", "argo", "git", "previous", "live", "policy", "settings")


def body(sample_id="intake-oom", **changes):
    return {k: samples.get(sample_id)[k] for k in FIELDS} | changes


def post(**changes):
    return client.post("/api/assess", json=body(**changes))


def test_health_and_samples():
    assert client.get("/health").json() == {"status": "ok"}
    assert [s["id"] for s in client.get("/api/incidents").json()] == [
        "intake-oom", "render-rollback", "triage-backlog", "case-api-freeze", "gateway-env"]


def test_an_image_from_outside_the_boundary_stops_the_plan():
    line = "kubectl set image deployment/evidence-intake intake=docker.io/library/intake:4.18.1"
    out = post(fix=line).json()
    assert out["recommended"] is None and len(out["violations"]) == 2
    assert "authorized registry" in out["violations"][0] and "digest" in out["violations"][1]
    assert post(fix=line, policy="").json()["violations"] == []


def test_a_fix_may_not_weaken_a_container_or_carry_a_secret():
    patch = '{"spec":{"template":{"spec":{"containers":[{"name":"intake","securityContext":{"privileged":true}}]}}}}'
    assert "runs privileged" in post(fix=f"kubectl patch deployment evidence-intake -p '{patch}'").json()["violations"][0]
    out = post(fix="kubectl set env deployment/evidence-intake DB_PASSWORD=hunter2").json()
    assert "plain text" in out["violations"][0]


def test_only_new_violations_count():
    old = {("", "ConfigMap", "c"): {"data": {"API_TOKEN": "a", "X": "1"}}}
    new = {("", "ConfigMap", "c"): {"data": {"API_TOKEN": "a", "X": "2"}}}
    assert check(old, new, read_policy("")) == []


def test_a_restart_needs_no_plan():
    out = post(fix="kubectl rollout restart deployment/evidence-intake").json()
    assert out["recommended"] == "as-is" and [p["id"] for p in out["plans"]] == ["as-is"]


def test_the_record_names_the_deviation_and_the_steps():
    out = post().json()
    text = next(p for p in out["plans"] if p["id"] == out["recommended"])["record"]
    assert "skip-reconcile=true" in text and "differs from Git for 12 min" in text and "```diff" in text


@pytest.mark.parametrize(("change", "says"), [
    ({"git": "a: [1"}, "not valid YAML at line"),
    ({"git": "just text"}, "apiVersion"),
    ({"git": "a: &x [1]\nb: [*x, *x]"}, "aliases"),
    ({"git": "[" * 500}, "nested"),
    ({"git": ""}, "Git manifests"),
    ({"argo": ""}, "Application"),
    ({"argo": "apiVersion: argoproj.io/v1alpha1\nkind: ApplicationSet\nmetadata: {name: x}"}, "ApplicationSet"),
    ({"live": "apiVersion: v1\nkind: Secret\nmetadata: {name: s}\ndata: {a: Yg==}"}, "leave Secret"),
    ({"fix": ""}, "type the kubectl command"),
    ({"fix": "kubectl scale deployment/evidence-intake --replicas=3"}, "change nothing"),
    ({"policy": "allow: all"}, "authorizedRegistries"),
    ({"settings": {"reviewMinutes": -4}}, "reviewMinutes"),
    ({"settings": {"start": "not a date"}}, "start"),
    ({"git": "x" * 90_000}, "80 kB"),
    ({"git": samples.get("intake-oom")["git"].replace("      containers:\n", "      containers: 7\n      other:\n")},
     "containers"),
])
def test_bad_input_gets_422_and_a_reason(change, says):
    r = post(**change)
    assert r.status_code == 422 and says in r.json()["error"], r.text


def test_a_huge_body_is_refused_while_it_arrives():
    r = post(git="x" * 700_000)
    assert r.status_code == 413 and "600 kB" in r.json()["error"]


def test_own_runbook_reports_a_refused_command_and_goes_on():
    r = client.post("/api/run", json=body(runbook="argocd app rollback evidence-intake\nargocd app sync nope")).json()
    assert r["verdict"] == "refused" and len(r["failed"]) == 2


def test_visitors_do_not_see_each_other():
    ids = [s["id"] for s in samples.listing()] * 4
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda i: post(**body(i)).json(), ids))
    assert [a["app"] for a in answers[:5]] == [
        "evidence-intake", "report-render", "triage-worker", "case-api", "collector-gateway"]
    assert answers[:5] == answers[5:10] == answers[15:]
