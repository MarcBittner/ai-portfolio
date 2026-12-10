import pytest
from fastapi.testclient import TestClient

from cfnimport import evaluate
from cfnimport.api import app
from cfnimport.narrate import note, problem_with
from cfnimport.plan import build
from cfnimport.samples import SAMPLES
from cfnimport.template import BadInput, load

client = TestClient(app)


def sample(name, adopt=False):
    s = SAMPLES[name]
    return build(load(s["template"]), s["live"], adopt)


def body(name, **extra):
    s = SAMPLES[name]
    return {"template": s["template"], "live": s["live"], **extra}


def test_core_stack_is_blocked_by_the_encryption_difference():
    p = sample("core")
    assert p["state"] == "blocked"
    db = p["resources"][0]
    assert db["action"] == "replace"
    assert [d["attr"] for d in db["diffs"] if d["replaces"]] == ["storage_encrypted"]
    assert p["summary"] == "Plan: 5 to import, 1 to add, 3 to change, 1 to destroy."


def test_adopting_reality_gives_zero_changes_and_lists_follow_ups():
    p = sample("core", adopt=True)
    assert p["state"] == "ready"
    assert p["summary"] == "Plan: 5 to import, 0 to add, 0 to change, 0 to destroy."
    assert any("port 22" in f for f in p["followups"])
    assert "storage_encrypted = true" in p["hcl"]
    assert p["hcl"].count("import {") == 5
    assert "password" not in p["hcl"].replace("ignore_changes  = [password]", "")


def test_untouched_stack_is_ready_without_edits():
    assert sample("reports")["state"] == "ready"


def test_custom_resource_is_left_in_cloudformation():
    p = sample("notify")
    assert p["state"] == "changes"
    assert [u["logical_id"] for u in p["unsupported"]] == ["WarmupHook"]


def test_labelled_cases_all_correct():
    r = evaluate.run()
    assert r["correct"] == r["total"]
    assert r["baseline_correct"] < r["total"]


def test_import_refused_until_zero_changes_then_stack_needs_retain():
    assert not client.post("/api/import", json=body("core", approver="Sam")).json()["imported"]
    assert not client.post("/api/import", json=body("core", adopt=True)).json()["imported"]
    done = client.post("/api/import", json=body("core", adopt=True, approver="Sam")).json()
    assert done["imported"]
    early = client.post("/api/retire", json=body("core", adopt=True, receipt=done["receipt"])).json()
    assert not early["allowed"] and "DonationsDb (holds data)" in early["message"]
    assert client.post("/api/retire", json=body("core", adopt=True, receipt=done["receipt"], retain=True)).json()["allowed"]
    assert not client.post("/api/retire", json=body("core", adopt=True, receipt="forged", retain=True)).json()["allowed"]


def test_hcl_escapes_interpolation():
    doc = load('{"Resources":{"T":{"Type":"AWS::SNS::Topic","Properties":{"TopicName":"t","DisplayName":"${file(\\"/etc/passwd\\")}"}}}}')
    assert '"$${file(' in build(doc, {})["hcl"]


@pytest.mark.parametrize("text", ["", "just words", "Resources: []", "a: &x [1]\nResources:\n  R: {Type: *x}", "Resources:\n  R: {Properties: {}}", "x" * 70_000])
def test_bad_templates_are_rejected(text):
    with pytest.raises(BadInput):
        load(text)


def test_bad_running_state_is_a_422():
    r = client.post("/api/plan", json={"template": SAMPLES["reports"]["template"], "live": {"ReportJobs": "nope"}})
    assert r.status_code == 422


def test_model_text_is_checked():
    p = sample("core")
    assert problem_with("This is safe to apply.", p)
    assert problem_with("It imports aws_s3_bucket.made_up.", p)
    assert problem_with("The plan has 0 to destroy.", p)
    assert not problem_with("Do not apply: aws_db_instance.donations_db would be replaced.", p)


def test_note_without_a_gateway_says_code_wrote_it(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert note(sample("core"))["source"].startswith("written by code")


def test_pages():
    assert client.get("/health").json()["status"] == "ok"
    assert "zero changes" in client.get("/").text
    assert "cfn-to-terraform-import" in client.get("/api/skill").text
