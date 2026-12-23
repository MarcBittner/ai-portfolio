import json

from drugintel import extract, report, resolve

TEXT = ("Sponsor: Northvale Therapeutics. Intervention: vexaglutide (formerly QBX-210), a GLP-1 receptor agonist. "
        "Condition: obesity. Study type: Phase 2.")
GOOD = {"drug": "vexaglutide", "other_names": ["QBX-210"], "company": "Northvale Therapeutics",
        "target": "GLP-1 receptor", "indication": "obesity", "phase": "Phase 2"}


def test_rules_read_names_target_and_phase():
    out = extract.extract(TEXT)
    assert out["reader"] == "Rules"
    assert out["record"] == {"kind": "program", "drug": "vexaglutide", "other_names": ["QBX-210"],
                             "company": "Northvale Therapeutics", "target": "GLP-1 receptor",
                             "indication": "Obesity", "phase": 2}


def test_model_may_write_both_names_in_one_field():
    record, _ = extract.verify({**GOOD, "drug": "vexaglutide (formerly QBX-210)", "other_names": []}, TEXT)
    assert record["drug"] == "vexaglutide" and record["other_names"] == ["QBX-210"]


def test_values_not_in_the_record_are_refused():
    for bad, why in [({"company": "Acme Pharma"}, "is not in the record"), ({"phase": "Phase 3"}, "phase"),
                     ({"indication": "NSCLC"}, "indication"), ({"other_names": []}, "also names")]:
        record, reason = extract.verify({**GOOD, **bad}, TEXT)
        assert record is None and why in reason


def test_model_gets_one_retry_then_rules_take_over():
    prompts = []

    def wrong(prompt):
        prompts.append(prompt)
        return json.dumps({**GOOD, "phase": "Phase 3"})

    out = extract.extract(TEXT, wrong)
    assert len(prompts) == 2 and "rejected" in prompts[1]
    assert out["reader"] == "Rules" and out["record"]["phase"] == 2


def test_model_answer_that_checks_out_is_kept():
    assert extract.extract(TEXT, lambda _: f"```json\n{json.dumps(GOOD)}\n```")["reader"] == "Language model"


def test_model_outage_is_not_retried():
    calls = []

    def down(prompt):
        calls.append(prompt)
        raise OSError("refused")

    assert extract.extract(TEXT, down)["record"] and len(calls) == 1


def test_resolution_follows_code_names_and_purchases():
    base = {"kind": "program", "target": "GLP-1 receptor", "indication": "Obesity"}
    rows = resolve.programs([
        {**base, "drug": "QBX-210", "other_names": [], "company": "Quillon Bio", "phase": 1, "published": 1,
         "document_id": 1},
        {"kind": "deal", "company": "Northvale Therapeutics", "acquired": "Quillon Bio", "published": 2,
         "document_id": 2},
        {**base, "drug": "vexaglutide", "other_names": ["QBX-210"], "company": "Quillon Bio", "phase": 2,
         "published": 3, "document_id": 3},
    ])
    assert [(p["name"], p["sponsor"], p["phase"]) for p in rows] == [("vexaglutide", "Northvale Therapeutics", 2)]


def test_briefing_that_adds_or_drops_a_program_is_replaced():
    a = {"name": "tesupatide", "aliases": [], "sponsor": "Harrowgate Pharma", "phase": 4, "target": "GIP/GLP-1 dual"}
    b = {**a, "name": "zelvorasib"}
    assert "brought in" in report.problem("tesupatide and zelvorasib", [a], [a, b])
    out = report.briefing("Who leads?", [a], [a, b], lambda _: "Nobody.")
    assert out["source"].startswith("Built from the table") and "left out" in out["checked"]
