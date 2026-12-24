import pytest
from fastapi.testclient import TestClient

from rehearsal.main import app

client = TestClient(app)
SAMPLES = {s["id"]: s for s in client.get("/api/samples").json()["pull_requests"]}


def body(name="load-board-api", **changes):
    sample = SAMPLES[name]
    return {**{k: sample[k] for k in ("live", "proposed", "facts")}, "hour": 8, **changes}


def test_rehearse_fix_and_rehearse_again():
    first = client.post("/api/rehearse", json=body()).json()
    assert first["verdict"]["status"] == "wait"
    text = client.post("/api/fix", json=body()).json()["proposed"]
    second = client.post("/api/rehearse", json=body(proposed=text)).json()
    assert second["result"]["failed"] < first["result"]["failed"] / 10
    assert any(line.startswith("+") and "RespectIgnoreDifferences" in line for line in second["diff"])
    later = client.post("/api/rehearse", json=body(proposed=text, next_deploy=True)).json()
    assert later["result"]["failed"] == 0


def test_the_guided_path_in_the_readme_shows_these_numbers():
    def failed(**changes):
        return client.post("/api/rehearse", json=body(**changes)).json()["result"]["failed"]

    def fixed(**changes):
        return client.post("/api/fix", json=body(**changes)).json()["proposed"]

    assert failed() == 102_472
    assert failed(proposed=fixed(only="replicas")) == 12_813
    every = fixed()
    assert failed(proposed=every) == 7_000
    assert failed(proposed=every, hour=2) == 210
    assert failed(proposed=every, next_deploy=True) == 0
    broken = {"next_deploy": True, "release": {"outcome": "errors"}}
    assert failed(proposed=every, **broken) == 40_320
    assert failed(proposed=fixed(proposed=every, only="guard", **broken), **broken) == 8_400


def test_one_visitor_does_not_change_what_another_sees():
    before = client.get("/api/samples").json()
    client.post("/api/fix", json=body())
    assert client.get("/api/samples").json() == before


DEPLOYMENT = "kind: Deployment\nmetadata: {name: a}\nspec: {template: {spec: {containers: [{name: a}]}}}\n"


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("", "no Deployment"),
        ("a: [", "not valid YAML"),
        ("just words", "must be a Kubernetes object"),
        ("replicas: {{ .Values.replicas }}", "YAML"),
        (DEPLOYMENT + "---\n" + DEPLOYMENT, "more than one"),
        (DEPLOYMENT.replace("spec: {template", "spec: {replicas: many, template"), "whole number"),
        (DEPLOYMENT.replace("spec: {template", "spec: {replicas: 5000, template"), "whole number"),
        (DEPLOYMENT.replace("containers: [{name: a}]", "containers: []"), "no containers"),
        ("a: &x [1]\nb: *x\n", "aliases"),
        ("[" * 50_000, "nest"),
        (
            DEPLOYMENT.replace(
                "spec: {template", "spec: {strategy: {rollingUpdate: {maxSurge: 0, maxUnavailable: 0}}, template"
            ),
            "refuses maxSurge 0",
        ),
    ],
)
def test_input_that_cannot_be_rehearsed_is_explained(text, says):
    answer = client.post("/api/rehearse", json=body(proposed=text))
    assert answer.status_code == 422
    assert says in answer.json()["detail"]


def test_wrong_facts_are_explained():
    facts = {**SAMPLES["load-board-api"]["facts"], "rps_per_pod": 0}
    answer = client.post("/api/rehearse", json=body(facts=facts))
    assert answer.status_code == 422 and "rps_per_pod" in answer.json()["detail"]


def test_a_bare_deployment_is_enough():
    answer = client.post("/api/rehearse", json=body(live=DEPLOYMENT, proposed=DEPLOYMENT, hour=2))
    assert answer.status_code == 200
    text = client.post("/api/fix", json=body(live=DEPLOYMENT, proposed=DEPLOYMENT, hour=2)).json()["proposed"]
    assert "readinessProbe" in text and "preStop" in text


def test_a_body_that_is_too_large_is_refused():
    assert client.post("/api/rehearse", content=b"x" * 500_000).status_code == 413


def test_boot_log_gives_the_facts():
    answer = client.post("/api/boot-log", json={"text": SAMPLES["load-board-api"]["boot_log"]}).json()
    facts = SAMPLES["load-board-api"]["facts"]
    assert (answer["boot_s"], answer["warm_s"]) == (facts["boot_s"], facts["warm_s"])


def test_a_wrong_address_leads_back_to_the_page():
    answer = client.get("/nope", headers={"accept": "text/html"})
    assert answer.status_code == 404 and 'href="/"' in answer.text
    assert client.get("/api/nope", headers={"accept": "text/html"}).json() == {"detail": "Not Found"}


def test_a_rehearsal_that_takes_too_long_is_refused_with_a_reason(monkeypatch):
    monkeypatch.setattr("rehearsal.main.PATIENCE_S", -1)
    answer = client.post("/api/rehearse", json=body())
    assert answer.status_code == 422 and "too many pods and steps" in answer.json()["detail"]
