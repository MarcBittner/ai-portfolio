"""The release check: what the assistant says under each build, and whether it may go live."""
import pytest

from wordinggate.answer import LATEST, Settings, ask, mask
from wordinggate.check import run
from wordinggate.documents import new_amendment, parse, sample_documents
from wordinggate.golden import GOLDEN, LF, QL

DOCS = sample_documents()
FIRST = Settings()
BEST = Settings(wording="in_force", cut="section", unsure="person")
NEW = parse(new_amendment())


def outcomes(result):
    return {r["id"]: r["outcome"] for r in result["results"]}


def test_first_build_is_held_and_names_the_plan_types():
    r = run(DOCS, GOLDEN, FIRST)
    assert r["verdict"] == "hold"
    assert sum(p["misquoted"] for p in r["plan_types"]) > 0
    assert {p["option"] for p in r["plan_types"]} == {"PPO", "HDHP", "EPO"}


def test_counts_add_up_for_every_build():
    for wording in ("any", "latest", "in_force"):
        for cut in ("words", "section"):
            for unsure in ("answer", "person"):
                r = run(DOCS, GOLDEN, Settings(wording=wording, cut=cut, unsure=unsure))
                for p in r["plan_types"]:
                    assert p["right"] + p["misquoted"] + p["handed_needlessly"] == p["tests"] == 10


def test_latest_wording_repairs_current_questions_and_breaks_earlier_and_future_ones():
    before = run(DOCS, GOLDEN, Settings(wording="any", cut="section"))
    r = run(DOCS, GOLDEN, Settings(wording="latest", cut="section"), compare_to=Settings(wording="any", cut="section"))
    now = outcomes(r)
    assert now["P1"] == now["P3"] == "right"
    # P2: 10 February, before Amendment 1. P5/H6: specialist change starts in 2027. P4: insulin change is HDHP only.
    assert {t for t in ("P2", "P5", "H6", "P4", "H2", "E2") if now[t] == "right"} == set()
    assert set(r["broke"]) == {i for i in now if outcomes(before)[i] == "right" and now[i] != "right"}


def test_wording_in_force_with_sections_may_be_released():
    r = run(DOCS, GOLDEN, BEST)
    # "knee" stands in no plan document, so P7 goes to a person although the MRI row would have answered it.
    assert {i: o for i, o in outcomes(r).items() if o != "right"} == {"P7": "handed over needlessly"}
    assert r["verdict"] == "release" and r["right"] == 29 and r["misquoted"] == 0
    assert run(DOCS, GOLDEN, BEST, right_share=95)["verdict"] == "hold"


def test_option_columns_get_lost_when_the_table_is_cut_by_words():
    wrong = Settings(wording="in_force", cut="words", unsure="answer")
    said = ask(DOCS, LF, "HDHP", "2026-09-08", "What does an ER visit cost?", wrong)
    assert said["value"].startswith("$250 copay")  # the PPO column
    good = ask(DOCS, LF, "HDHP", "2026-09-08", "What does an ER visit cost?", BEST)
    assert good["value"] == "20% after deductible"


def test_a_benefit_the_plan_never_mentions_goes_to_a_person():
    q = "Is LASIK eye surgery covered?"
    assert ask(DOCS, QL, "PPO", "2026-09-02", q, BEST)["handed_over"]
    assert not ask(DOCS, QL, "PPO", "2026-09-02", q, Settings("in_force", "section", "answer"))["handed_over"]


def test_conflicting_amendments_go_to_a_person():
    twin = parse("Document: Twin\nGroup: Larkspur Foods\nKind: amendment\nAdopted: 2026-03-10\nEffective: 2026-04-01\n\n"
                 "## 3.1 Physical and occupational therapy\nThe plan covers up to 25 visits per calendar year.")
    a = ask([*DOCS, twin], LF, "PPO", "2026-05-12", "How many physical therapy visits?", BEST)
    assert a["handed_over"] and "Twin" in a["reason"]


def test_new_amendment_makes_exactly_the_tests_it_touches_stale():
    r = run([*DOCS, NEW], GOLDEN, BEST)
    assert [s["id"] for s in r["stale"]] == ["E4", "E5"]
    assert r["verdict"] == "hold"
    assert r["stale"][0]["suggested_value"] == "12 chiropractic visits"
    assert r["stale"][1]["suggested_value"] == "$120 copay"


def test_confirming_the_stale_answers_opens_the_gate_again():
    docs = [*DOCS, NEW]
    stale = run(docs, GOLDEN, BEST)["stale"]
    ok = {s["id"]: {"value": s["suggested_value"], "condition": s["suggested_condition"], "basis": s["now_basis"]}
          for s in stale}
    assert run(docs, GOLDEN, BEST, confirmed=ok)["verdict"] == "release"


@pytest.mark.parametrize("value", ["$90 copay", "$12", "20 copay"])
def test_a_confirmed_answer_that_the_wording_does_not_contain_is_refused(value):
    docs = [*DOCS, NEW]
    stale = run(docs, GOLDEN, BEST)["stale"]
    ok = {s["id"]: {"value": s["suggested_value"], "condition": s["suggested_condition"], "basis": s["now_basis"]}
          for s in stale}
    ok["E5"]["value"] = value  # the wording says $120 copay
    r = run(docs, GOLDEN, BEST, confirmed=ok)
    assert outcomes(r)["E5"] == "stale" and r["verdict"] == "hold" and value in r["stale"][0]["refused"]


def test_a_confirmation_does_not_outlive_the_wording_it_was_given_for():
    ok = {"E5": {"value": "$120 copay", "condition": "", "basis": "some other document | 2.1/mri or ct scan"}}
    assert "E5" in [s["id"] for s in run([*DOCS, NEW], GOLDEN, BEST, confirmed=ok)["stale"]]


def test_stricter_and_looser_limits_change_the_verdict():
    only_needless = Settings(wording="in_force", cut="words", unsure="person")
    r = run(DOCS, GOLDEN, only_needless, right_share=0, misquotes=30)
    assert r["verdict"] == "release"
    assert run(DOCS, GOLDEN, only_needless)["verdict"] == "hold"


@pytest.mark.parametrize("raw,clean", [
    ("Member Jane Doe asks: how many PT visits?", "Member [name] asks: how many PT visits?"),
    ("ID W123456789, born 04/12/1981, how many visits?", "ID [member id], born [date], how many visits?"),
    ("SSN 123-45-6789 call 802-555-0147 or a.b@example.com", "SSN [ssn] call [phone] or [email]"),
    ("Does the EPO cover an MRI?", "Does the EPO cover an MRI?"),
])
def test_personal_details_are_masked(raw, clean):
    assert mask(raw)[0] == clean


def test_latest_ignores_the_date_of_service():
    a = ask(DOCS, LF, "PPO", "2025-03-01", "How many PT visits?", Settings(LATEST, "section", "answer"))
    assert "20 visits" in a["quote"]


@pytest.mark.parametrize("group,option,question", [
    (QL, "PPO", "What does an MRI cost out of network?"),
    (LF, "PPO", "What is the out-of-network copay for a specialist?"),
    (LF, "HDHP", "What does a non-network specialist visit cost?"),
])
def test_an_in_network_price_is_not_quoted_for_care_outside_the_network(group, option, question):
    assert ask(DOCS, group, option, "2026-09-10", question, BEST)["handed_over"]


def test_out_of_network_finds_the_section_that_says_outside_the_network():
    a = ask(DOCS, QL, "EPO", "2026-09-10", "Does the plan pay out of network?", BEST)
    assert not a["handed_over"] and "nothing outside the network" in a["answer"]


def test_a_question_that_fits_two_rows_goes_to_a_person():
    a = ask(DOCS, LF, "PPO", "2026-05-12", "What is the deductible?", BEST)
    assert a["handed_over"] and "one person" in a["reason"] and "family" in a["reason"]
    assert ask(DOCS, LF, "PPO", "2026-05-12", "What is the family deductible?", BEST)["value"] == "$1,500"


def test_a_question_about_a_price_is_not_answered_with_a_visit_limit():
    a = ask(DOCS, LF, "PPO", "2026-05-12", "What does PT cost?", BEST)
    assert a["handed_over"] and "price" in a["reason"]


def test_a_test_that_expected_silence_becomes_stale_when_an_amendment_speaks():
    eye = parse("Document: Eye\nGroup: Quarry Lane Schools\nKind: amendment\nOptions: PPO\nEffective: 2026-08-01\n\n"
                "## 3.9 Eye surgery\nThe plan pays up to $1,000 for LASIK eye surgery.")
    r = run([*DOCS, eye], GOLDEN, BEST)
    assert [s["id"] for s in r["stale"]] == ["P10"] and r["misquoted"] == 0
    s = r["stale"][0]
    ok = {"P10": {"value": s["suggested_value"], "condition": "", "basis": s["now_basis"]}}
    r = run([*DOCS, eye], GOLDEN, BEST, confirmed=ok)
    assert outcomes(r)["P10"] == "right" and r["verdict"] == "release"
