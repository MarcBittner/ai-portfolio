from eoh import draft, engine
from eoh.library import SYSTEMS

S08 = next(s for s in SYSTEMS if s["id"] == "S08")
F08 = engine.findings([S08])
CAL = engine.calibration()
C1 = next(c for c in CAL["candidates"] if c["id"] == "C1")


def test_step_accepts_and_rejects():
    assert draft.verify_step("Platform should name an owner and write the runbook.", S08, F08)[0]
    assert not draft.verify_step("Platform should fix it in 30 days.", S08, F08)[0]
    assert not draft.verify_step("Platform should waive the audit log.", S08, F08)[0]
    assert not draft.verify_step("Data should name an owner.", S08, F08)[0]
    assert not draft.verify_step("Platform fixes [S08].", S08, F08)[0]


def test_adr_requires_blocking_facts_and_known_ids():
    assert draft.verify_adr("No agreement [D1a]; a leak was measured [D1c].")[0]
    assert not draft.verify_adr("Vendor keeps prompts [D1b].")[0]
    assert not draft.verify_adr("No agreement [D1a], leak [D1c], and [D1x].")[0]
    assert not draft.verify_adr("No agreement [D1a], leak [D1c], 99 cases [D1e].")[0]
    assert not draft.verify_adr("Fully safe [D1a] [D1c].")[0]


def test_debrief_checks_verdict_and_weakest_dimension():
    ok = "Two votes before calibration, one after: no hire. Probe data modeling next."
    assert draft.verify_debrief(ok, C1, CAL["need"], CAL["bar"])[0]
    assert not draft.verify_debrief("Hire, strong in data modeling.", C1, CAL["need"], CAL["bar"])[0]
    assert not draft.verify_debrief("No hire after 1 vote.", C1, CAL["need"], CAL["bar"])[0]
    assert not draft.verify_debrief("No hire, probe data modeling, 7 votes.", C1, CAL["need"], CAL["bar"])[0]


def test_debrief_rejects_unanimous_claim():
    text = "The decision was unanimous: no hire. Probe data modeling next."
    assert not draft.verify_debrief(text, C1, CAL["need"], CAL["bar"])[0]
