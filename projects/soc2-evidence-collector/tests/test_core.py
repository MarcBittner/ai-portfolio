import json
from pathlib import Path

from sec import controls, draft, evals, intake
from sec.snapshot import baseline


def test_eval_gate_passes():
    result = evals.run()
    assert result["ok"], [r for r in result["intake"] + result["collector"] if not r["ok"]]


def test_missing_field_fails_not_skips():
    snap = baseline()
    del snap["mdm"]["devices"][0]["filevault"]
    row = next(m for m in controls.evaluate(snap)["matrix"] if m["id"] == "MAC-1")
    assert not row["ok"] and "not collected" in row["results"][0]["observed"]


def test_hostile_shapes_do_not_crash():
    for snap in ({"okta": []}, {"okta": {"users": [1]}}, {"github": {"repos": "x"}}, {"aws": {"cloudtrail": 3}}):
        assert controls.evaluate(snap)["passing"] == 0


def test_drift_reports_the_fix():
    snap = baseline()
    before = controls.evaluate(snap)
    controls.remediate(snap, "IAM-2", "r.okafor@example.test")
    assert "IAM-2 r.okafor@example.test" in controls.drift(before, controls.evaluate(snap))["fixed"]


def test_gate_cannot_be_ticked_past_a_stop():
    sample = next(s for s in intake.SAMPLES if s["id"] == "emergency")
    fields = intake.read(sample["text"], sample["from"])
    found = intake.flags(sample["text"], fields)
    assert not intake.gate(fields, found, {"callback", "basis", "scope", "second"})["release"]


def test_clean_request_releases_only_when_complete():
    sample = intake.SAMPLES[0]
    fields = intake.read(sample["text"], sample["from"])
    found = intake.flags(sample["text"], fields)
    assert not intake.gate(fields, found, {"callback"})["release"]
    assert intake.gate(fields, found, {"callback", "basis", "scope"})["release"]


def test_model_reading_drops_invented_values():
    text = intake.SAMPLES[0]["text"]
    reply = json.dumps({"type": "search warrant", "reference": "CR-2026-4471", "accounts": ["user_88213", "user_8"],
                        "deadline": "2027-01-01"})
    kept, rejected = intake.verify_reading(reply, text)
    assert kept == {"reference": "CR-2026-4471", "accounts": ["user_88213"]}
    assert len(rejected) == 3
    assert intake.verify_reading("no json here", text) == ({}, ["reply was not JSON"])


def test_reference_prefix_is_not_a_difference():
    sample = intake.SAMPLES[0]
    rules = intake.read(sample["text"], sample["from"])["reference"]
    for said in ("SUBPOENA No. CR-2026-4471", "No. CR-2026-4471.", "CR-2026-4471"):
        assert intake.verify_reading(json.dumps({"reference": said}), sample["text"])[0]["reference"] == rules
    assert "reference" not in intake.verify_reading(json.dumps({"reference": "SUBPOENA No. CR-9999-1"}), sample["text"])[0]


def test_page_does_not_understate_the_model_wait():
    page = (Path(intake.__file__).parent / "static" / "index.html").read_text()
    assert "up to a minute" not in page and "takes over a minute" in page


def test_ticket_draft_check():
    args = ("AWS-1", "ci-deploy", "241 days old")
    assert draft.verify("The key for ci-deploy is 241 days old. Rotate it.", *args)[0]
    assert not draft.verify("The key for ci-deploy is 500 days old.", *args)[0]
    assert not draft.verify("A key is old.", *args)[0]
    assert not draft.verify("The ci-deploy key was rotated.", *args)[0]
