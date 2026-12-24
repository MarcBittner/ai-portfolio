from itertools import combinations

import pytest
from helpers import comp, design, flow, lines, sample

from phipath import fixes
from phipath.fixes import FIXES, PAIRS_THAT_ADD_NOTHING, apply_fixes, clearing_sets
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


@pytest.mark.parametrize("text", sample_designs())
def test_a_shared_part_leaves_nothing_for_the_teams_own_version_to_do(text):
    # The search relies on this: it never tries such a pair.
    d = parse_design(text)
    for both in PAIRS_THAT_ADD_NOTHING:
        assert apply_fixes(d, set(both)).model_dump() == apply_fixes(d, {both[0]}).model_dump()


def test_the_search_stays_small_when_a_design_breaks_every_rule(monkeypatch):
    d = design(lines(comp("ehr", "records", runs_in="ca", holds_patient_data=True), comp("p", "person", runs_in="ca"),
                     comp("a", "agent", runs_in="ca"), comp("m", "model", run_by="supplier"), comp("ix", "index"),
                     comp("boss", "employer", run_by="supplier"),
                     # Held abroad by a supplier: no fix clears it, so every combination is tried.
                     comp("old", "records", run_by="supplier", agreement=True, holds_patient_data=True)),
               lines(flow("p", "a", "question"), flow("ehr", "a", "note_text", auth="none"), flow("a", "m", "prompt"),
                     flow("m", "a", "completion"), flow("a", "ehr", "note_text", auth="none"),
                     flow("a", "ix", "document"), flow("ix", "a", "document"), flow("a", "boss", "note_text")),
               clients=3, stays="ca")
    assert len({f.rule for f in check(d)}) == 6
    tried = []
    monkeypatch.setattr(fixes, "apply_fixes", lambda *a: tried.append(1) or apply_fixes(*a))
    assert clearing_sets(d) == []
    assert len(tried) <= 768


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


def test_no_design_text_is_kept_between_requests():
    clearing_sets(sample("Triage notes, Canada"))
    assert fixes.known and all(isinstance(k, bytes) and len(k) == 32 for k in fixes.known)
    assert "Triage" not in repr(fixes.known)
