import pytest

from sizer import data, design, discover, evaluate


def test_floor_sizing_matches_hand_calculation():
    fl = data.CUSTOMERS["cedar-point"]["sites"][0]["floors"][1]
    w = design.wireless(fl)
    assert (w["clients"], w["aps"], w["by"]) == (180, 8, "coverage")
    assert design.floor_load(fl, 8)["ports_needed"] == 77 and design.floor_load(fl, 8)["poe_w"] == 400.0


def test_switch_choice_is_cheapest_that_fits_poe_and_ports():
    model, n = design.pick_switches(100, 2600)
    assert n * design.SWITCHES[model]["poe_w"] * design.POE_USABLE >= 2600 and n * design.SWITCHES[model]["ports"] >= 100


@pytest.mark.parametrize("cid", ["cedar-point", "mesa-verde"])
def test_clean_customers_are_ready(cid):
    d = design.build(cid)
    assert d["status"] == "ready" and all(k["status"] != "fail" for k in d["checks"])


def test_overlapping_clinic_is_blocked_with_the_right_cause():
    d = design.build("bluff-street")
    failed = [k for k in d["checks"] if k["status"] == "fail"]
    assert d["status"] == "blocked" and [k["id"] for k in failed] == ["addressing"]
    assert "lake/staff 10.20.0.0/16 overlaps river/staff 10.20.4.0/22" in failed[0]["detail"]
    fix = d["fixes"][0]
    assert "lake/staff" in fix["cause"] and "locked" in fix["cause"]
    assert list(fix["apply"]["renumber"]) == ["river/staff"]


def test_applying_the_fix_makes_the_design_ready_and_keeps_the_locked_subnet():
    renumber = design.build("bluff-street")["fixes"][0]["apply"]["renumber"]
    d = design.build("bluff-street", renumber=renumber)
    assert d["status"] == "ready" and "10.20.0.1/16" in d["config"] and renumber["river/staff"] in {v["subnet"] for s in d["sites"] for v in s["vlans"]}


def test_nothing_is_ready_while_any_validator_fails():
    for inject in evaluate.DEFECTS:
        d = design.build("bluff-street", renumber={"river/staff": "10.60.0.0/22"}, inject=inject)
        assert d["status"] == "blocked", inject


def test_config_parser_round_trips_the_plan():
    d = design.build("cedar-point")
    parsed = design.parse_config(d["config"])
    assert sorted(parsed["l2"]) == sorted((v["vlan"], v["vni"]) for s in d["sites"] for v in s["vlans"])
    assert {v for v, _ in parsed["l3"]} <= set(design.VRFS)


def test_bom_totals_add_up():
    b = design.build("mesa-verde")["bom"]
    assert b["hardware"] == sum(line["qty"] * line["unit"] for line in b["lines"])
    assert b["subscription_year"] == b["devices"] * design.SUB_PER_DEVICE


def test_extraction_cites_its_source_line_and_quotes_it():
    notes = data.CUSTOMERS["bluff-street"]["notes"]
    r = discover.extract(notes)
    for item in r["requirements"] + r["risks"] + r["feedback"]:
        n = int(item["source"].split(":")[1])
        assert item["quote"] and item["quote"] in notes[n - 1]
    assert {"shared_range", "locked_addr"} <= {i["id"] for i in r["risks"]}


def test_notes_without_a_trigger_give_nothing():
    assert discover.extract(["The lobby has a nice view."]) == {"requirements": [], "risks": [], "feedback": [], "plan": []}


def test_eval_gate_passes_offline():
    assert evaluate.run()["gate"] == "PASS"
