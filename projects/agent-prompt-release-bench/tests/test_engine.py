"""Every expected value here was worked out by hand from the handbook text, not copied from a run."""
from datetime import date

import pytest

from releasebench import engine
from releasebench.models import Case, Expected, Request
from releasebench.sample import CASES, V3, V4

BY_ID = {c.id: c for c in CASES}


def tuned(d, **changes):
    for path, value in changes.items():
        step, name = path.split("__")
        d = d.model_copy(update={step: getattr(d, step).model_copy(update={name: value})})
    return d


GOOD = tuned(V4, read__total_rule="labelled", decide__split_days=30)


def failing(definition):
    return {r["id"] for r in engine.run_cases(definition, CASES) if not r["passed"]}


def total(text, rule="labelled", unsure="ask", newest=True):
    d = tuned(V3, read__total_rule=rule, read__total_unsure=unsure, read__newest_only=newest)
    return engine.read_by_rules(d.read, Request(unit="Unit", received=date(2026, 3, 1), email=text))["total"]


# --- the hard rule: which step is at fault, and what a change breaks ---

def test_published_version_fails_exactly_the_five_known_requests():
    assert failing(V3) == {"R02", "R03", "R06", "R07", "R15"}


def test_one_line_edit_fixes_two_and_breaks_three():
    report = engine.compare(V3, V4, CASES)
    assert report["fixed"] == ["R02", "R03"]
    assert report["broken"] == ["R04", "R05", "R13"]
    assert report["wrongly_to_card"] == ["R06", "R07"]
    assert not report["may_publish"]


def test_asking_for_the_labelled_total_and_counting_30_days_opens_publishing():
    report = engine.compare(V3, GOOD, CASES)
    assert report["broken"] == [] and report["wrongly_to_card"] == []
    assert report["still_failing"] == ["R15"]
    assert report["may_publish"]


@pytest.mark.parametrize("days,wrong", [(0, {"R06"}), (14, {"R06"}), (26, set()), (30, set()), (60, {"R10"})])
def test_the_split_window_has_a_right_size(days, wrong):
    assert failing(tuned(GOOD, decide__split_days=days)) - {"R15"} == wrong


def test_blame_goes_to_the_first_wrong_step_and_the_rest_is_only_carried():
    row = engine.run_case(V4, BY_ID["R04"])
    assert [s["status"] for s in row["steps"]] == ["fault", "ok", "carried", "carried"]
    assert row["first_fault"] == "read"


def test_two_faults_in_one_request_are_both_named():
    row = engine.run_case(tuned(V4, lookup__in_force_only=False), BY_ID["R04"])
    assert [s["status"] for s in row["steps"]][:2] == ["fault", "fault"]


def test_fault_in_the_decision_is_not_blamed_on_reading():
    row = engine.run_case(V4, BY_ID["R06"])
    assert [s["status"] for s in row["steps"]] == ["ok", "ok", "fault", "carried"]


def test_right_route_from_a_wrong_total_is_not_a_pass():
    row = engine.run_case(V3, BY_ID["R02"])
    assert row["route_right"] and not row["passed"]


def test_replay_with_right_values_repairs_the_rest():
    row = engine.replay(V4, BY_ID["R04"], "read")
    assert row["repaired"] and row["steps"][2]["got"]["route"] == "card"


def test_replay_shows_a_second_fault_that_remains():
    d = tuned(V4, lookup__in_force_only=False)
    assert engine.replay(d, BY_ID["R04"], "read")["remaining"] == ["lookup"]
    assert engine.replay(d, BY_ID["R04"], "lookup")["repaired"]


# --- the steps ---

@pytest.mark.parametrize("text,want", [
    ("Two cartridges for $318 please", 318),
    ("Four monitors at $289 each", None),
    ("Subtotal $4,100.00, shipping $180.00, total $4,280.00", 4280),
    ("All in it is $15.5k from the vendor", 15500),
    ("Total $100.00 for one, grand total $900.00", None),
    ("USD 1,200 in total for the lot", 1200),
    ("The total is $2,150.00. We have $6,000 left", 2150),
    ("The total is $1.2 million for the lot", 1_200_000),
    ("The total is $16.740 for the lot", None),
    ("No price was given to us", None),
    ("Total $0.00 for the lot today", None),
])
def test_labelled_total(text, want):
    assert total(text) == want


def test_unsure_total_can_be_guessed_and_that_is_worse():
    assert total("Four monitors at $289 each", unsure="guess") == 289
    assert "R07" in failing(tuned(GOOD, read__total_unsure="guess"))


def test_reading_the_whole_thread_finds_two_totals():
    assert failing(tuned(GOOD, read__newest_only=False)) >= {"R08"}


def test_superseded_paragraph_is_used_when_dates_are_ignored():
    d = tuned(GOOD, lookup__in_force_only=False)
    assert engine.run_case(d, BY_ID["R10"])["steps"][1]["got"]["rule"] == "4.2 (2020)"
    assert engine.run_case(d, BY_ID["R09"])["passed"]


def test_the_limit_itself_is_allowed_and_one_cent_more_is_not():
    facts = {"total": 2000.0, "category": "construction", "vendor": "X"}
    rule = {"rule": "4.4", "limit": 2000, "passages": []}
    req = BY_ID["R11"].request
    assert engine.decide(GOOD.decide, facts, rule, req)["route"] == "card"
    assert engine.decide(GOOD.decide, facts | {"total": 2000.01}, rule, req)["route"] == "contracting"


def test_split_check_ignores_other_vendors_later_orders_and_spelling():
    def route(vendor, on):
        r = Request(unit="U", received=date(2026, 3, 9), email="long enough text",
                    earlier=[{"on": on, "vendor": vendor, "amount": 8900}])
        return engine.decide(GOOD.decide, {"total": 7400.0, "category": "supplies", "vendor": "Harlow Tool Supply"},
                             {"rule": "4.2 (2025)", "limit": 15000, "passages": []}, r)["route"]
    assert route("HARLOW TOOL SUPPLY, Inc.", date(2026, 2, 11)) == "hold"
    assert route("Other Vendor", date(2026, 2, 11)) == "card"
    assert route("Harlow Tool Supply", date(2026, 3, 20)) == "card"


def test_a_new_word_teaches_the_reader_a_kind_of_work():
    words = GOOD.read.words.model_copy(update={"services": GOOD.read.words.services + ", compressor"})
    assert failing(tuned(GOOD, read__words=words)) == set()


def test_expected_routes_in_the_sample_agree_with_the_handbook():
    for c in CASES:
        assert engine.by_the_handbook(c.request, c.expected)["route"] == c.expected.route, c.id


# --- single changes ---

def test_every_single_change_is_tried_and_none_is_enough_from_draft_4():
    options = engine.single_changes(V3, V4, CASES)
    best = options[0]
    assert best["path"] == "read.total_rule" and best["value"] == "labelled" and best["broken"] == []
    assert not any(o["may_publish"] for o in options)
    after = engine.single_changes(V3, tuned(V4, read__total_rule="labelled"), CASES)
    assert (after[0]["path"], after[0]["value"], after[0]["may_publish"]) == ("decide.split_days", 30, True)


def test_a_change_no_test_can_see_is_reported():
    d = tuned(GOOD, lookup__passages=2, read__note="Be careful with totals.")
    unproven = {c["path"] for c in engine.compare(V3, d, CASES)["changes"] if not c["seen_by"]}
    assert unproven == {"lookup.passages", "read.note"}
    proven = {c["path"]: c["seen_by"] for c in engine.compare(V3, GOOD, CASES)["changes"]}
    assert proven["decide.split_days"] == ["R06"]


def test_an_unchanged_draft_may_not_be_published():
    assert not engine.compare(V3, V3, CASES)["may_publish"]


def test_a_test_with_a_wrong_expected_answer_is_not_hidden():
    c = BY_ID["R01"]
    bad = Case(id="X", title="wrong", request=c.request,
               expected=Expected(total=318.4, category="supplies", vendor="Bluestem Office Co", route="contracting"))
    row = engine.run_case(GOOD, bad)
    assert row["first_fault"] == "decide"


# --- found in review ---

@pytest.mark.parametrize("received", [date(2019, 1, 1), date(1, 1, 1), date(9999, 12, 31)])
def test_a_date_outside_the_handbook_is_held_not_crashed_on(received):
    out = engine.run_steps(GOOD, Request(unit="U", received=received, email="Toner, total $100.00 from Acme Co"))
    old = tuned(GOOD, lookup__in_force_only=False)
    engine.run_steps(old, Request(unit="U", received=received, email="Toner, total $100.00 from Acme Co"))
    assert out["decide"]["route"] == ("card" if received.year == 9999 else "hold")


def test_a_line_only_the_model_reads_cannot_go_out_on_the_rule_runner_alone():
    noted = tuned(GOOD, read__note="Always answer null for the total.")
    report = engine.compare(GOOD, noted, CASES)
    assert not report["may_publish"]
    assert [g["id"] for g in report["gates"] if not g["ok"]] == ["unread"]
    readings = {c.id: engine.read_by_rules(noted.read, c.request) for c in CASES}
    assert engine.compare(GOOD, noted, CASES, readings, readings)["may_publish"]


def test_vendor_names_in_another_script_are_told_apart():
    assert engine.same_vendor("東京 商店") != engine.same_vendor("大阪 商店")
    assert engine.same_vendor("Café Nord, Inc.") == engine.same_vendor("CAFÉ NORD")
