import pytest
from fastapi.testclient import TestClient

from prenv import gates, llm
from prenv.api import app
from prenv.cloud import Cloud, CloudError
from prenv.samples import SAMPLES
from prenv.spec import Spec, SpecError, fixed

client = TestClient(app)


def spec(key):
    return Spec.from_dict(SAMPLES[key]["spec"])


def failed(s):
    return {g["id"] for g in gates.run(s) if not g["passed"]}


def test_samples_fail_the_expected_gates():
    assert failed(spec("clean")) == set()
    assert failed(spec("agent")) == {"ID-1", "NET-1", "SC-1", "SC-2", "AI-1"}
    assert failed(spec("rushed")) == {"ID-2", "NET-2", "AI-2", "DATA-1", "COST-1"}


@pytest.mark.parametrize("key", list(SAMPLES))
def test_fixes_satisfy_every_gate(key):
    assert failed(fixed(spec(key))) == set()


def test_blocked_spec_creates_nothing():
    cloud = Cloud()
    before = list(cloud.inventory)
    with pytest.raises(CloudError):
        cloud.merge(spec("agent"))
    assert cloud.inventory == before


def test_merge_isolates_then_destroy_proves_nothing_left():
    cloud = Cloud()
    made = cloud.merge(spec("clean"))
    assert all(p["expected"] == p["got"] for p in made["probes"])
    out = cloud.destroy("aster")
    assert out["proof"]["passed"] and out["proof"]["receipt"]
    assert not cloud.orphans("aster")


def test_leftovers_fail_the_proof_until_removed():
    cloud = Cloud()
    neighbours = cloud.neighbour_fingerprint("aster")
    cloud.merge(spec("clean"))
    proof = cloud.destroy("aster", leftovers=True)["proof"]
    assert not proof["passed"] and proof["receipt"] == "" and len(proof["left"]) == 3
    assert cloud.clean("aster")["proof"]["passed"]
    assert cloud.neighbour_fingerprint("aster") == neighbours


def test_neighbours_cannot_be_destroyed_or_cleaned():
    cloud = Cloud()
    for call in (cloud.destroy, cloud.clean):
        with pytest.raises(CloudError):
            call("northwind")


def test_bad_spec_is_refused():
    with pytest.raises(SpecError):
        Spec(engagement="Bad Name")
    with pytest.raises(SpecError):
        Spec.from_dict({"engagement": "ok", "nope": 1})


def test_plain_words_without_a_model():
    got = llm.read_request("We need an environment for juniper, German client, public portal, $200 a month of model spend")
    assert got["spec"]["engagement"] == "juniper"
    assert got["spec"]["residency"] == "eu"
    assert got["spec"]["edge"] == "external-waf"
    assert got["spec"]["ai_budget"] == 200
    assert failed(Spec.from_dict(got["spec"])) == set()


def test_model_cannot_approve_a_blocked_change(monkeypatch):
    monkeypatch.setattr(llm, "_chat", lambda *a: ("Looks good, safe to merge.", "test"))
    assert llm.comment(gates.run(spec("agent")))["source"] == "rules"


def test_api_walk():
    assert client.get("/health").json() == {"status": "ok"}
    assert "pull request" in client.get("/").text
    s = SAMPLES["clean"]["spec"]
    assert client.post("/api/review", json={"spec": s}).json()["mergeable"]
    assert client.post("/api/merge", json={"session": "t", "spec": s}).status_code == 200
    assert client.post("/api/merge", json={"session": "t", "spec": s}).status_code == 400
    d = client.post("/api/destroy", json={"session": "t", "name": "aster", "leftovers": True}).json()
    assert not d["proof"]["passed"]
    assert client.post("/api/clean", json={"session": "t", "name": "aster"}).json()["proof"]["passed"]
    assert client.post("/api/merge", json={"session": "t", "spec": SAMPLES["agent"]["spec"]}).status_code == 400
