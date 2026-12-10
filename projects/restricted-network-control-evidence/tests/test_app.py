import pytest
import yaml
from fastapi.testclient import TestClient

from ncevidence import changes, controls, llm
from ncevidence.api import app
from ncevidence.render import ENVIRONMENTS, render

client = TestClient(app)


@pytest.mark.parametrize("env", ENVIRONMENTS)
def test_every_environment_meets_every_control_with_cited_lines(env):
    files = render(env)
    for text in files.values():
        assert list(yaml.safe_load_all(text))
    report = controls.report(env, files)
    assert report["failed"] == [] and report["deploy"] == "allowed"
    for row in report["controls"]:
        assert row["evidence"], row["id"]
        for cite in row["evidence"]:
            assert files[cite["file"]].splitlines()[cite["line"] - 1].strip() == cite["text"]


@pytest.mark.parametrize("env", ENVIRONMENTS)
@pytest.mark.parametrize("change,broken", [("open-egress", ["SC-7"]), ("latest-tag", ["SI-7"]), ("inline-password", ["IA-5"]), ("wildcard-role", ["AC-6"])])
def test_each_risky_change_breaks_only_its_control(env, change, broken):
    report = controls.report(env, changes.propose(env, change))
    assert report["failed"] == broken and report["deploy"] == "blocked"
    assert report["files_sha256"] != controls.bundle_hash(render(env))


def test_connections_follow_the_policy():
    reach = {env: changes.connect(env, render(env), "egress-gateway")["allowed"] for env in ENVIRONMENTS}
    assert reach == {"commercial": True, "gov-high": False, "il5": False}
    for env in ENVIRONMENTS:
        assert changes.connect(env, render(env), "database")["allowed"]
        assert not changes.connect(env, render(env), "internet")["allowed"]
        assert not changes.connect(env, render(env), "other-namespace")["allowed"]
    assert changes.connect("il5", changes.propose("il5", "open-egress"), "internet")["allowed"]


def test_removing_default_deny_fails_boundary():
    files = render("il5")
    files["network-policy.yaml"] = files["network-policy.yaml"].split("---\n", 1)[1]
    assert controls.report("il5", files)["failed"] == ["SC-7"]


def test_unreadable_file_fails_closed():
    files = {**render("il5"), "deployment.yaml": "kind: Deployment\n"}
    assert controls.report("il5", files)["deploy"] == "blocked"


def test_model_reply_is_rejected_when_it_goes_beyond_the_facts():
    row = controls.report("il5", changes.propose("il5", "open-egress"))["controls"][0]
    facts = llm.facts(row, "Isolated")
    assert not llm.grounded("All good, traffic is locked down.", facts, "fail")
    assert not llm.grounded("This control is not met; 4096 hosts are exposed.", facts, "fail")
    assert llm.grounded("This control is not met because egress is open.", facts, "fail")


def test_api_without_a_model_answers_from_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/api/build", params={"env": "gov-high"}).json()["report"]["deploy"] == "allowed"
    out = client.get("/api/answer", params={"control": "SC-7"}).json()
    assert out["tier"] == "offline" and "network-policy.yaml line" in out["text"]
    assert client.get("/api/build", params={"env": "nope"}).status_code == 404
    assert client.get("/api/connect", params={"target": "nope"}).status_code == 404
