import copy

import pytest
from fastapi.testclient import TestClient

from jenkins_migration import diff, evaluate, fleet, harness, jenkins, model, narrate, samples
from jenkins_migration.api import app

client = TestClient(app)


def run(sid):
    return diff.run(samples.SAMPLES[sid]["text"])


def test_every_sample_matches_its_labels_and_loses_nothing():
    for sid, s in samples.SAMPLES.items():
        r = run(sid)
        assert {m["id"] for m in r["manual"]} | {f["id"] for f in r["findings"]} == set(s["expect"])
        assert r["counts"]["lost"] == 0


def test_java_service_structure():
    j = jenkins.parse(samples.SAMPLES["java-service"]["text"])
    assert [s["name"] for s in j["stages"]] == ["Build", "Checks", "Image", "Deploy staging", "Deploy production"]
    assert [b["name"] for b in j["stages"][1]["parallel"]] == ["Unit tests", "Lint"]
    assert j["stages"][3]["when"]["branch"] == ["main"]
    assert j["stages"][4]["input"]["submitter"] == "release-managers"
    assert j["options"]["timeout"] == 40


def test_approval_splits_the_ci_stage_and_says_so():
    r = run("java-service")
    types = [s["stage"]["type"] for s in harness.yaml.safe_load(r["yaml"])["pipeline"]["stages"]]
    assert types == ["CI", "Approval", "CI"]
    assert any(x["aspect"] == "workspace" and x["status"] == "changed" for x in r["rows"])


def test_secrets_variables_and_retry_are_converted():
    y = run("java-service")["yaml"]
    assert 'getValue("registry-login_password")' in y
    assert "<+pipeline.sequenceId>" in y
    assert "retryCount: 2" in y


def test_cron_hash_becomes_fixed_minute_and_is_reported_changed():
    r = run("node-nightly")
    assert "expression: 0 2 * * 1-5" in r["trigger_yaml"]
    assert any(x["aspect"] == "trigger" and x["status"] == "changed" for x in r["rows"])


def test_branch_glob_condition():
    assert 'codebase.branch> =~ "release/.*"' in run("node-nightly")["yaml"]


def test_unconvertible_steps_fail_loudly_not_silently():
    r = run("legacy-shared-lib")
    assert "NOT CONVERTED" in r["yaml"] and "exit 1" in r["yaml"]
    assert {m["id"] for m in r["manual"]} >= {"GROOVY-SCRIPT", "DOWNSTREAM-JOB", "PLUGIN-SONAR", "SHARED-LIB"}
    assert "needs a person" in r["verdict"] or "need a person" in r["verdict"]


def test_security_rules():
    ids = {f["id"] for f in run("legacy-shared-lib")["findings"]}
    assert ids == {"SEC-CURL-PIPE-SH", "SEC-HARDCODED-SECRET", "SEC-PROD-NO-APPROVAL"}
    assert run("python-lib")["findings"] == []


def test_scan_steps_are_added_and_labelled_added():
    r = run("java-service")
    assert r["scans_added"] and "Semgrep" in r["yaml"]
    assert any(x["status"] == "added" for x in r["rows"])
    off = diff.run(samples.SAMPLES["java-service"]["text"], add_scans=False)
    assert not off["scans_added"] and "Semgrep" not in off["yaml"]


def test_diff_detects_a_dropped_step():
    j = jenkins.parse(samples.SAMPLES["java-service"]["text"])
    conv = harness.convert(j)
    doc = copy.deepcopy(conv["pipeline"])
    grp = doc["pipeline"]["stages"][0]["stage"]["spec"]["execution"]["steps"][0]["stepGroup"]
    grp["steps"] = [s for s in grp["steps"] if s["step"]["type"] != "Run"]
    broken = {**conv, "yaml": harness.dump(doc)}
    d = diff.compare(j, broken)
    assert not d["equivalent"] and d["counts"]["lost"] >= 1


def test_diff_detects_an_altered_command():
    j = jenkins.parse(samples.SAMPLES["python-lib"]["text"])
    conv = harness.convert(j)
    d = diff.compare(j, {**conv, "yaml": conv["yaml"].replace("pytest -q", "pytest -x")})
    assert any(r["status"] == "lost" and r["aspect"] == "cmd" for r in d["rows"])


def test_parse_errors():
    with pytest.raises(jenkins.ParseError):
        jenkins.parse("node { sh 'make' }")
    with pytest.raises(jenkins.ParseError):
        jenkins.parse("pipeline {\n  stages {\n    stage('A') {\n")


def test_one_line_blocks_and_triple_quoted_scripts():
    j = jenkins.parse("pipeline {\n agent { label 'x' }\n stages {\n  stage('A') {\n   steps {\n    sh '''\n     echo 1\n     echo 2\n    '''\n   }\n  }\n }\n}\n")
    assert j["agent"]["kind"] == "label"
    assert "echo 2" in j["stages"][0]["steps"][0]["cmd"]


def test_fleet_is_deterministic_and_matches_ground_truth():
    a = fleet.analyse()
    assert a["summary"]["jobs"] == 120 and a["summary"]["lost_total"] == 0
    assert sum(a["summary"]["classes"].values()) == 120
    for j in a["jobs"]:
        want = {m for f, m in fleet.MANUAL_FEATURES.items() if f in j["truth"]}
        assert set(j["detected_manual"]) == want


def test_eval_gate_passes_offline():
    assert evaluate.run()["passed"]


def test_narrate_without_gateway_uses_code(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    f = narrate.first_item(run("legacy-shared-lib"))
    assert f["source"] == "code" and f["first"].startswith("SEC-")


def _fake(text):
    return lambda *a, **k: {"text": text, "tier": "fallback", "model": "m", "label": "small"}


def test_narrate_accepts_only_real_items(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    r = run("legacy-shared-lib")
    monkeypatch.setattr(model, "chat", _fake('{"first":"SHARED-LIB@pipeline","why":"everything depends on it"}'))
    assert narrate.first_item(r)["first"] == "SHARED-LIB@pipeline"
    monkeypatch.setattr(model, "chat", _fake('{"first":"MADE-UP@x","why":"?"}'))
    assert narrate.first_item(r)["source"] == "code"
    monkeypatch.setattr(model, "chat", _fake("no json here"))
    assert narrate.first_item(r)["source"] == "code"


def test_api_flow():
    assert client.get("/health").json()["status"] == "ok"
    r = client.post("/api/convert", json={"sample": "java-service"}).json()
    assert r["ok"] and r["equivalent"]
    assert client.post("/api/convert", json={"text": "not a pipeline"}).json()["ok"] is False
    assert client.post("/api/convert", json={}).status_code == 422
    assert client.post("/api/convert", json={"sample": "nope"}).status_code == 404
    assert client.get("/api/fleet/5").json()["text"].startswith(("@Library", "pipeline"))
    assert client.get("/api/fleet/999").status_code == 404
    assert client.get("/api/eval").json()["passed"]
    assert "Jenkins" in client.get("/").text
