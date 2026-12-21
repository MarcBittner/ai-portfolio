import pytest

from deploy_kit import connectors, engine, pipeline, standards


def test_extractor_reports_unmodelled_standard():
    ex = standards.extract("Racks: 10\nPower redundancy: 2N+1\nFloor finish: epoxy")
    assert ex.config["racks"] == 10
    assert {g["text"] for g in ex.gaps} == {"Floor finish: epoxy", "power_redundancy: 2N+1"}


def test_engine_derates_heat_and_adds_redundancy():
    cfg = {
        "racks": 100, "kw_per_rack": 10, "margin_pct": 10, "ambient_c": 45, "cooling_unit_kw": 100,
        "cooling_redundancy": "N+2", "ups_module_kw": 250, "power_redundancy": "2N",
    }
    s = engine.size(cfg)
    assert s["cooling_unit_effective_kw"] == 90.0
    assert s["cooling_units"] == s["cooling_n"] + 2
    assert s["ups_modules"] == 2 * s["ups_n"]


def test_unmapped_layer_blocks_delivery_until_rule_added():
    held = pipeline.run("hyperscale", accept_model=True)
    assert not held["delivered"] and held["layers"]["unmapped"] == ["E-POWR-TEMP"]
    assert pipeline.run("hyperscale", {"E-POWR-TEMP": "HS-ELEC-TEMP"}, True)["delivered"]


def test_schedule_mismatch_is_reported_with_delta():
    r = pipeline.run("epc")
    assert [f["kind"] for f in r["findings"]] == ["schedule"]
    assert "10 cooling units, engine requires 11" in r["findings"][0]["title"]


def test_engine_gap_never_delivers():
    r = pipeline.run("developer", {"M-HVAC-OLD": "HED-M-OLD"}, True)
    assert not r["delivered"] and r["findings"][0]["kind"] == "engine-gap"


@pytest.mark.parametrize("cid", list(standards.CUSTOMERS))
def test_doc_numbers_follow_each_customers_pattern(cid):
    c = standards.CUSTOMERS[cid]
    rows = connectors.doc_register(standards.extract(c["standards"]).config["doc_template"], c["project"])
    assert connectors.check_numbers(rows, c["doc_pattern"]) == []


def test_pm_payload_uses_customer_field_names():
    a = pipeline.run("hyperscale")["pm_payload"]["items"][0]
    b = pipeline.run("epc")["pm_payload"]["items"][0]
    assert set(a) == {"ref", "title", "owner", "due", "severity"}
    assert set(b) == {"id", "subject", "assignee", "needed_by", "priority"}
