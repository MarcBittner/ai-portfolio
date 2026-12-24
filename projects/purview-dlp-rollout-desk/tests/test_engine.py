from fastapi.testclient import TestClient

from dlprollout import coach, data, engine, export
from dlprollout.api import app

client = TestClient(app)


def test_untuned_policies_fail_the_override_gate():
    for p in data.POLICIES:
        assert not engine.gate(p["id"], {"stage": "tip"}, approver="Named Owner")["ready"], p["id"]


def test_suggested_tuning_passes_the_gate():
    for p in data.POLICIES:
        cfg = engine.suggest(p["id"], "override")
        assert cfg, p["id"]
        assert engine.gate(p["id"], {**cfg, "stage": "tip"}, approver="Named Owner")["ready"], p["id"]


def test_counts_add_up_and_raising_count_loses_leaks():
    base = engine.simulate("evidence-usb", {})
    assert base["matched"] == base["caught"] + base["false_positives"] == base["events"]
    assert engine.simulate("evidence-usb", {"min_count": 6})["missed"] > 0


def test_block_needs_owner_and_rollback():
    cfg = {**engine.suggest("evidence-usb", "block"), "stage": "override"}
    assert not engine.gate("evidence-usb", cfg)["ready"]
    assert engine.gate("evidence-usb", cfg, "Lab lead", "Two false blocks in one day")["ready"]


def test_ambiguous_cases_keep_other_policies_out_of_block():
    assert engine.suggest("pii-mail", "block") is None


def test_baseline_counts_stopped_leaks_only_when_enforced():
    assert engine.baseline({})["stopped"] == 0
    assert engine.baseline({"pii-mail": {"stage": "block"}})["stopped"] == 10
    assert engine.baseline({})["covered"] == len(data.POLICIES)


def test_powershell_follows_the_stage():
    assert "-Mode TestWithoutNotifications" in export.powershell("cards-share", {})
    text = export.powershell("cards-share", {"stage": "override"})
    assert "-Mode Enable" in text and "-NotifyAllowOverride WithJustification" in text
    assert 'Value="Block"' in export.powershell("evidence-usb", {"stage": "block"})


def test_coach_rejects_values_and_wrong_outcome():
    assert not coach.valid("Your number 123-45-6789 was blocked.", "block")
    assert not coach.valid("This was blocked.", "tip")
    assert coach.valid("This was blocked. Use the managed share.", "block")
    assert coach.coach("pii-mail", "tip")["source"] == "template"


def test_api():
    assert client.get("/health").json()["events"] == len(data.EVENTS)
    out = client.post("/api/evaluate", json={"policy": "secrets-ai"}).json()
    assert out["next"] == "tip" and out["powershell"].startswith("# Generated")
    assert client.post("/api/evaluate", json={"policy": "nope"}).status_code == 404
    bad = {"policy": "secrets-ai", "config": {"exceptions": ["x"]}}
    assert client.post("/api/evaluate", json=bad).status_code == 422
    assert client.get("/").status_code == 200
