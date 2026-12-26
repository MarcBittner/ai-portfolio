from pathlib import Path

import pytest

from csrcheck import trust
from csrcheck.check import check
from csrcheck.read import sentences
from csrcheck.tables import TableError, parse
from csrcheck.write import section

DATA = Path(__file__).parents[1] / "src" / "csrcheck" / "data"
T = parse((DATA / "tables.csv").read_text())
NEW = parse((DATA / "tables_new_cut.csv").read_text())
DRAFT = (DATA / "draft.txt").read_text()


def one(text, tables=T, alpha=0.05):
    return check(tables, text, alpha)["sentences"][0]


def kinds(text, **k):
    return {f["kind"] for f in one(text, **k)["findings"] if f["level"] != "ok"}


@pytest.mark.parametrize(("text", "kind"), [
    ("Nausea was reported by 27 patients on 100 mg.", "value"),
    ("Nausea was reported by 11.9% of patients on 100 mg.", "other group"),
    ("In the full analysis set, nausea was reported by 21.7% on 100 mg.", "population"),
    ("At Week 12, HbA1c changed by −0.92 with 100 mg.", "visit"),
    ("HbA1c was significantly reduced with 50 mg.", "significance"),
    ("Neither dose significantly reduced HbA1c.", "significance"),
    ("Serious adverse events were less frequent with 100 mg than with placebo.", "direction"),
    ("The hazard ratio for nausea with 100 mg was 2.61.", "no source"),
    ("Nausea was significantly more frequent with 100 mg.", "no source"),
    ("Nausea on 100 mg was 21.7%, which is well tolerated.", "judgement"),
])
def test_each_fault_is_named(text, kind):
    assert one(text)["level"] == "wrong"
    assert kind in kinds(text)


@pytest.mark.parametrize("text", [
    "Nausea was reported by 21.7% of patients in the 100 mg group (26 of 120) and 8.3% on placebo (10 of 121).",
    "The rates of nausea were 21.7%, 11.9% and 8.3% with 100 mg, 50 mg and placebo, respectively.",
    "HbA1c fell by 0.92 with 100 mg.",
    "The 100 mg dose significantly reduced HbA1c, but the 50 mg dose did not reach significance.",
    "The mean reduction in HbA1c was greater with 100 mg than with placebo.",
    "About 22% of patients on 100 mg reported nausea.",
    "There were no deaths.",
])
def test_true_sentences_pass(text):
    assert one(text)["level"] == "ok", one(text)["findings"]


def test_rounding_is_half_up_and_never_more_exact_than_the_table():
    assert one("Nausea was reported by 11.9% on 50 mg.")["level"] == "ok"
    assert one("Nausea was reported by 11% on 50 mg.")["level"] == "wrong"
    assert one("Nausea was reported by 11.86% on 50 mg.")["level"] == "wrong"


def test_p_values_and_limits():
    for ok in ("p<0.001", "p<0.0001", "p < .05"):
        assert one(f"The HbA1c difference for 100 mg was −0.71 ({ok}).")["level"] == "ok", ok
    assert one("The HbA1c difference for 100 mg was −0.71 (p=0.0001).")["level"] == "wrong"
    assert one("The HbA1c difference for 50 mg was −0.31 (p<0.05).")["level"] == "wrong"
    assert one("HbA1c was significantly reduced with 50 mg.", alpha=0.1)["level"] == "ok"


def test_a_sentence_takes_its_subject_from_the_one_before():
    r = check(T, "HbA1c changed by −0.92 with 100 mg. The difference from placebo was −0.70 for 100 mg.")["sentences"]
    assert [s["level"] for s in r] == ["ok", "wrong"]


@pytest.mark.parametrize("text", [
    "Nausea was reported by 21.7% on the higher dose.",
    "Vomiting was reported by 4.2% of patients on 100 mg.",
    "Nausea on 100 mg was mostly mild.",
    "The rates of nausea were 21.7% and 11.9% with 100 mg, 50 mg and placebo, respectively.",
])
def test_what_cannot_be_tied_to_a_cell_goes_to_a_person(text):
    assert one(text)["level"] == "unclear"


@pytest.mark.parametrize(("text", "kind"), [
    ("Nausea was reported by 21.7% of women on 100 mg.", "words"),
    ("Nausea was not reported by 21.7% of patients on 100 mg.", "words"),
    ("Serious adverse events were not reported by seven patients on 100 mg.", "words"),
    ("In the per-protocol set, nausea was reported by 21.7% on 100 mg.", "words"),
    ("The median change from baseline in HbA1c was −0.92 with 100 mg.", "words"),
    ("The change in nausea from baseline was 21.7% with 100 mg.", "words"),
    ("There were no deaths or serious adverse events.", "result"),
    ("Nausea was reported by 26 patients on 100 mg and placebo.", "group"),
    ("There were 26 nausea events on 100 mg.", "events"),
    ("Nausea was reported by fewer than 26 patients on 100 mg.", "bound"),
    ("The HbA1c difference for 100 mg was −0.71 (99% CI −1.02 to −0.40).", "level"),
    ("Treatment with 100 mg reduced nausea to 21.7% of patients.", "direction"),
])
def test_a_right_number_with_words_the_tables_do_not_settle_goes_to_a_person(text, kind):
    assert one(text)["level"] == "unclear"
    assert kind in kinds(text)


@pytest.mark.parametrize(("text", "kind"), [
    ("The difference from 50 mg in HbA1c was −0.71 for 100 mg.", "no source"),
    ("The difference between 50 mg and 100 mg in HbA1c was −0.71.", "no source"),
    ("HbA1c was significantly reduced with 100 mg compared with 50 mg.", "no source"),
    ("HbA1c was significantly increased with 100 mg.", "direction"),
    ("Nausea was reported by 21.7% of patients on 100 mg (Table 14.3.9).", "table"),
])
def test_a_right_number_in_the_wrong_comparison_is_wrong(text, kind):
    assert one(text)["level"] == "wrong"
    assert kind in kinds(text)


@pytest.mark.parametrize("text", [
    "The LS mean reduction in HbA1c was 0.92% with 100 mg versus 0.21% with placebo.",
    "The HbA1c difference for 50 mg was −0.31 (p>0.05).",
    "Nausea was reported by 21.7% of patients on 100 mg (Table 14.3.2).",
    "There was no statistically significant difference in HbA1c change between 50 mg and placebo (p=0.052).",
])
def test_the_usual_ways_to_write_it_pass(text):
    assert one(text)["level"] == "ok", one(text)["findings"]


def test_the_planted_faults_and_the_result_left_out():
    r = check(T, DRAFT)
    assert [i for i, s in enumerate(r["sentences"], 1) if s["level"] == "wrong"] == [3, 6, 8, 9, 11]
    assert [i for i, s in enumerate(r["sentences"], 1) if s["level"] == "unclear"] == [7]
    assert ("Change from baseline in HbA1c (%)", "Study drug 50 mg") in {(g["measure"], g["arm"]) for g in r["left_out"]}
    assert not r["ready"]


def test_new_tables_make_only_the_touched_sentences_wrong():
    text = section(T)
    assert check(T, text)["ready"]
    stale = [s["measures"][0] for s in check(NEW, text)["sentences"] if s["level"] == "wrong"]
    assert stale == ["HbA1c below 7.0%", "HbA1c below 7.0%", "Serious adverse event"]
    assert check(NEW, section(NEW))["ready"]


def test_one_digit_in_a_cited_cell_is_noticed():
    r = trust.one_digit(T, section(T), 0.05)
    assert r["cells"] == len(T.cells)
    assert r["missed"] == []
    # '22%' stays right when 21.7 becomes 21.8, and the self-test says so instead of claiming a catch.
    assert trust.one_digit(T, "About 22% of patients on 100 mg reported nausea.", 0.05)["caught"] == 0


def test_the_labelled_sentences_give_the_numbers_the_page_shows():
    r = trust.labelled()
    good = next(x for x in r["rows"] if x["good"])
    bad = [x for x in r["rows"] if not x["good"]]
    assert (good["total"], good["ok"], good["person"], good["wrong"]) == (52, 42, 9, 1)
    assert (sum(x["total"] for x in bad), sum(x["wrong"] for x in bad), sum(x["person"] for x in bad), sum(x["ok"] for x in bad)) == (66, 35, 28, 3)
    assert r["fresh"] == {"faulty": 14, "passed": 3}


def test_positions_point_at_the_words():
    text = "Nausea was reported by 27 patients on 100\u00a0mg. HbA1c changed by −0.29 with 100 mg."
    for s in check(T, text)["sentences"]:
        for f in s["findings"]:
            assert s["text"][f["start"]:f["end"]].replace("−", "-").strip().lower() == f["said"].lower()


def test_sentences_do_not_break_inside_numbers():
    assert len(sentences("HbA1c below 7.0% vs. placebo. Nausea was 8.3%.")) == 2


@pytest.mark.parametrize(("csv", "says"), [
    ("", "empty"),
    ("a,b\n1,2", "Missing: table"),
    ("table,population,measure,words,arm,stat,value\n1,S,Nausea,,A,pct,x", "Line 2: value"),
    ("table,population,measure,words,arm,stat,value\n1,S,Nausea,,A,rate,1", "Line 2: stat"),
    ("table,population,measure,words,arm,stat,value\n1,S,Nausea,,A,n,1\n1,S,Nausea,,A,n,2", "Line 3: the same cell"),
    ("table,population,measure,words,arm,stat,value\n1,S,Nausea,,A,n,1e9999999", "Line 2: value"),
    ("table,population,measure,words,arm,stat,value\n1,S,Nausea,,A,n,NaN", "Line 2: value"),
])
def test_bad_tables_name_the_line(csv, says):
    with pytest.raises(TableError, match=says):
        parse(csv)


def test_a_table_pasted_from_a_spreadsheet_with_other_names():
    t = parse("Table\tPopulation\tMeasure\tWords\tArm\tStat\tValue\n9.1\tSafety set\tRash\trash\tArm A\tpct\t4.0\n9.1\tSafety set\tRash\trash\tArm B\tpct\t6.5\n")
    assert one("Rash was seen in 6.5% with Arm B and 4.0% with Arm A.", tables=t)["level"] == "ok"
    assert one("Rash was seen in 6.5% with Arm A.", tables=t)["level"] == "wrong"


def test_a_group_called_a_or_1_does_not_take_the_article_or_a_number():
    head = "table,population,measure,words,arm,stat,value\n"
    lettered = parse(head + "1,Safety set,Rash,rash,Arm A,pct,4.0\n1,Safety set,Rash,rash,Arm B,pct,6.5\n")
    assert one("Rash as a reaction was seen in 6.5% with Arm B.", tables=lettered)["findings"][0]["level"] == "ok"
    numbered = parse(head + "1,Safety set,Rash,rash,Cohort 1,pct,1.0\n1,Safety set,Rash,rash,Cohort 2,pct,2.5\n")
    assert one("Rash was seen in 1.0% with Cohort 1 and 2.5% with Cohort 2.", tables=numbered)["level"] == "ok"
