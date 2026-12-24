import itertools
import math

from signoff import engine, writer


def test_k_of_n_matches_enumeration():
    a, n, k = 0.9, 5, 3
    total = sum(math.prod(a if up else 1 - a for up in s) for s in itertools.product([0, 1], repeat=n) if sum(s) >= k)
    assert math.isclose(engine.k_of_n(a, n, k), total)


def test_data_hall_is_held_and_redundancy_fixes_only_availability():
    before = engine.assess("dc")
    assert not before["model"]["met"]
    assert before["model"]["worst_block"] == "PCS"
    after = engine.assess("dc", {"PCS": {"installed": 7, "spares": 1}, "XFR": {"spares": 1}})
    assert after["model"]["met"], after["model"]
    refs = {r["ref"] for r in after["releases"]["construction"]["reasons"]}
    assert refs == {"R1", "R4", "XFR", "F1"}
    assert not after["releases"]["quotation"]["yes"]


def test_quotation_can_pass_while_construction_waits():
    r = engine.assess("hospital")["releases"]
    assert r["quotation"]["yes"]
    assert [x["ref"] for x in r["construction"]["reasons"]] == ["R1"]


def test_standard_block_releases():
    assert engine.assess("peak")["releases"]["construction"]["yes"]


def test_datasheet_only_block_counts_for_less():
    m = engine.assess("dc")["model"]
    assert m["backed_pct"] < m["datasheet_pct"]


def test_changes_are_clamped():
    s = engine.site("dc", {"PCS": {"installed": 99, "spares": -1}})
    pcs = next(b for b in s["blocks"] if b["id"] == "PCS")
    assert (pcs["installed"], pcs["spares"]) == (9, 0)
    assert engine.site("dc", {"PCS": {"spares": 5}})["blocks"][1]["spares"] == 1


def test_rule_memo_passes_its_own_check():
    for site_id in engine.BY_ID:
        result = engine.assess(site_id)
        for release in ("quotation", "construction"):
            writer.check_memo(writer.template_memo(result, release), result, release)
