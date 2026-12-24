from itertools import combinations

import pytest
from helpers import comp, design, flow, lines, sample

from phipath.fixes import FIXES, apply_fixes, clearing_sets
from phipath.model import parse_design
from phipath.sample import sample_designs
from phipath.trace import check


def left(name, *fixes):
    return sorted({f.rule for f in check(apply_fixes(sample(name), set(fixes)))})


def test_shared_gateway_clears_the_trace_log():
    assert left("Visit note drafts", "gateway") == []


def test_shared_gateway_moves_canadian_text_abroad_until_it_runs_there_too():
    after = check(apply_fixes(sample("Triage notes, Canada"), {"gateway"}))
    assert [(f.rule, f.at) for f in after] == [("left_country", "shared_gateway")]
    assert left("Triage notes, Canada", "gateway", "second_country") == []
    # An agreement does not move the supplier, and a team cannot move somebody else's service.
    assert left("Triage notes, Canada", "own_agreement", "own_country") == ["left_country"]


def test_gateway_cannot_strip_the_phone_number_from_a_text_message():
    after = check(apply_fixes(sample("Care gap outreach agent"), {"gateway", "sign_in", "sign_off"}))
    assert [(f.rule, f.at) for f in after] == [("no_agreement", "sms")]
    assert left("Care gap outreach agent", "own_agreement", "sign_in", "sign_off") == []


def test_applying_a_fix_leaves_the_design_as_it_was():
    d = sample("Visit note drafts")
    before = d.model_dump()
    apply_fixes(d, set(FIXES))
    assert d.model_dump() == before


@pytest.mark.parametrize("text", sample_designs())
def test_the_clearing_sets_are_all_the_smallest_ones(text):
    d = parse_design(text)
    brute = []
    for n in range(5):
        for c in combinations(FIXES, n):
            if not any(b <= set(c) for b in brute) and not check(apply_fixes(d, set(c))):
                brute.append(set(c))
    assert sorted(map(sorted, clearing_sets(d))) == sorted(map(sorted, brute))


def test_a_design_no_fix_can_clear_has_no_set():
    # Canadian data held by a supplier that runs in the US only: moving it is not ours to do.
    d = design(comp("ehr", "records", run_by="supplier", agreement=True, holds_patient_data=True) + "\n"
               + comp("a", "app", runs_in="ca"), flow("ehr", "a", "tokens"), stays="ca")
    assert clearing_sets(d) == []


def test_shared_search_index_and_sign_off_queue_also_run_at_home_first():
    d = design(lines(comp("ehr", "records", runs_in="ca", holds_patient_data=True),
                     comp("ix", "index", runs_in="ca"), comp("b", "agent", runs_in="ca")),
               lines(flow("ehr", "ix", "document"), flow("ix", "b", "document")), clients=4, stays="ca")
    assert sorted({f.rule for f in check(apply_fixes(d, {"index"}))}) == ["left_country"]
    assert sorted(map(sorted, clearing_sets(d))) == [["index", "second_country"], ["own_index"]]
