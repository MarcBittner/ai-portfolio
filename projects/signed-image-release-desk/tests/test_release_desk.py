from fastapi.testclient import TestClient

from release_desk import data, evaluate, policy, triage
from release_desk.oci import build, compare
from release_desk.web import app

client = TestClient(app)


def test_pinned_build_is_reproducible_and_unpinned_is_not():
    layers = data.layers("1.0.0", data.CLEAN_SBOM)
    assert build(layers, clock=1).index_digest == build(layers, clock=2).index_digest
    assert compare(build(layers, pinned=False, clock=1), build(layers, pinned=False, clock=2))


def test_release_gates():
    assert client.post("/api/release", json={"scenario": "clean"}).json()["published"]
    for name, failed in (("drift", {"reproducible"}), ("unsafe", {"lint", "advisories"})):
        out = client.post("/api/release", json={"scenario": name}).json()
        assert not out["published"] and out["provenance"] is None
        assert {g["name"] for g in out["gates"] if not g["ok"]} == failed


def test_delivery_refuses_each_attack():
    assert client.post("/api/deliver", json={"attack": "none"}).json()["admitted"]
    expected = {"swapped-layer": "every blob hashes to its name",
                "moved-tag": "signature is for this image",
                "laptop-build": "built by the release pipeline",
                "wrong-key": "signature matches the release key"}
    for attack, check in expected.items():
        out = client.post("/api/deliver", json={"attack": attack}).json()
        assert [c["name"] for c in out["checks"] if not c["ok"]] == [check]


def test_retention_keeps_what_sites_run_and_naive_rule_does_not():
    out = client.post("/api/retention", json={"keep_releases": 1}).json()
    assert out["delete"] and not out["broken"] and out["naive"]["broken"]


def test_next_version():
    tags = ["4.4.1", "4.10.0", "pr-1"]
    assert policy.next_version(tags, "fix") == "4.10.1"
    assert policy.next_version(tags, "breaking") == "5.0.0"


def test_model_answer_is_checked_against_the_log():
    log = "#1 ERROR: no space left on device"
    ok = '{"class":"disk","step":"x","evidence":"no space left on device","fix":"prune"}'
    checked = triage.validate(ok, log)[0]
    assert checked["fix"] == triage.CLASSES["disk"] and checked["suggestion"] == "prune"
    assert triage.validate(ok.replace("no space left on device", "invented line"), log)[0] is None
    assert triage.validate("not json", log)[0] is None


def test_model_path_labels_tier_and_rejection(monkeypatch):
    reply = {"text": '{"class":"auth","evidence":"made up line"}', "tier": "fallback", "model": "m"}
    monkeypatch.setattr(triage.llm, "chat", lambda *a, **k: reply)
    out = triage.triage("#1 ERROR: no space left on device")
    assert out["source"] == "rules" and "rejected" in out["note"]


def test_eval_gate_passes_offline():
    report = evaluate.run()
    assert report["gate"]
    assert not any(r["ok"] for r in report["rows"] if r["held_out"])
