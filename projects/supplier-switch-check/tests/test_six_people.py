"""The six people written by hand, from the raw files of both suppliers to the cent."""
import pytest
from helpers import ALL_RULES, DRAFT, imported, job, sample, side

from switchcheck.compare import compare

ANSWERS = {"P-014": ("no", "yes"), "P-031": ("no", "yes"), "P-077": ("no", "yes"), "P-090": ("yes", "none"), "P-052": ("no", "no"),
           "P-108": ("no", "no")}
INCOME = {  # current supplier, new supplier with the first importer
    "P-014": ("3206.67", "3806.67"),
    "P-031": ("3400.00", "3541.67"),
    "P-077": ("3293.33", "3618.83"),
    "P-090": ("3900.00", "180 of 330 days needed"),
    "P-052": ("3206.67", "3206.67"),
    "P-108": ("1683.33", "1683.33"),
}


@pytest.fixture(scope="module")
def six(tmp_path_factory):
    old, new = sample(tmp_path_factory.mktemp("six"), "--only", "hand")
    return imported(old, ALL_RULES), imported(new, DRAFT), imported(new, ALL_RULES)


def shown(result, which, name="average_income"):
    v = result[which]["values"][name]
    return v["value"] if v["kind"] == "number" else v["reason"]


@pytest.mark.parametrize("person", INCOME)
def test_current_against_the_first_importer(six, person):
    old, draft, _ = six
    result = compare(job(person, side(old[person], True), side(draft[person], False), detail=True))["result"]
    assert (shown(result, "left"), shown(result, "right")) == INCOME[person]
    assert (result["left"]["answer"], result["right"]["answer"]) == ANSWERS[person]


def test_p014_has_one_cause_and_twelve_records(six):
    old, draft, _ = six
    reply = compare(job("P-014", side(old["P-014"], True), side(draft["P-014"], False), detail=True))
    assert reply["detail"]["explain"]["average_income"]["shares"] == [{"cause": "own_transfer", "share": "600.00"}]
    rows = [r for r in reply["detail"]["rows"] if "average_income" in r["moves"]]
    assert len(rows) == 12
    assert {(r["right"]["cents"], r["right"]["text"]) for r in rows} == {(60000, "TRANSFER FROM SAVINGS")}


@pytest.mark.parametrize("person,cause", [("P-031", "pending_twice"), ("P-077", "direction")])
def test_the_other_two_have_the_cause_they_were_written_for(six, person, cause):
    old, draft, _ = six
    reply = compare(job(person, side(old[person], True), side(draft[person], False), detail=True))
    assert [s["cause"] for s in reply["detail"]["explain"]["average_income"]["shares"]] == [cause]


@pytest.mark.parametrize("person", ["P-014", "P-031", "P-077", "P-052", "P-108"])
def test_the_three_rules_bring_the_number_back(six, person):
    old, _, ruled = six
    result = compare(job(person, side(old[person], True), side(ruled[person], True)))["result"]
    assert shown(result, "left") == shown(result, "right") == INCOME[person][0]
    assert result["changed"] in ("same", "numbers")


def test_p052_moves_between_two_versions_of_the_definitions(six):
    p = six[0]["P-052"]
    reply = compare(job("P-052", side(p, True, "v1"), side(p, True, "v2"), mode="definitions", detail=True))
    assert (shown(reply["result"], "left"), shown(reply["result"], "right")) == ("3706.67", "3206.67")
    assert reply["detail"]["explain"]["average_income"]["shares"] == [{"cause": "window_kind", "share": "-500.00"}]
    rows = [r for r in reply["detail"]["rows"] if "average_income" in r["moves"]]
    assert (600000, "2025-12-10") in {(r["left"]["cents"], r["left"]["date"]) for r in rows if r["left"]}


def test_an_edited_window_lists_each_record_once_with_all_its_causes(six):
    p = six[0]["P-052"]
    shorter = {"kind": "trailing_months", "months": 6, "min_history_days": 170}
    reply = compare(job("P-052", side(p, True, "v1"), side(p, True, "v2", shorter), mode="definitions", detail=True))
    rows = [r for r in reply["detail"]["rows"] if "average_income" in r["moves"]]
    refs = [(r["left"] or r["right"])["ref"] for r in rows]
    assert len(refs) == len(set(refs))
    # v1 counts 26 pay days and the bonus, the edited version the 13 pay days from 15 June on. They share 12.
    before, after = [{r[s]["ref"] for r in rows if r[s]} for s in ("left", "right")]
    assert (len(before - after), len(after - before), len(before & after)) == (15, 1, 0)
    bonus = next(r for r in rows if r["left"] and r["left"]["cents"] == 600000)
    assert bonus["moves"]["average_income"] == ["window_kind", "window_length"]
    # Neither change alone puts 5 June outside: only the two together do.
    on = {r["left"]["date"]: r["moves"]["average_income"] for r in rows if r["left"]}
    assert on["2026-06-05"] == ["window_kind", "window_length"]
    # Still inside twelve months up to the day before the fetch, so only the length puts it outside.
    assert on["2026-01-02"] == ["window_length"]


def test_p108_loses_nothing(six):
    old, _, ruled = six
    for person in (old["P-108"], ruled["P-108"]):
        reply = compare(job("P-108", side(person, False), side(person, True)))
        assert reply["result"]["changed"] == "same" and reply["result"]["moved"] == []
        assert reply["result"]["right"]["not_proven"] == 0
        assert person["counts"]["joined"] == 0
        gifts = [r for r in person["records"] if r["cents"] == 50000 and r["direction"] == "in"]
        assert len(gifts) == 2 and gifts[0]["date"] == gifts[1]["date"]
