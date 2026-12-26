import copy

import pytest

from doseproof.reading import run

CONFIG = {
    "columns": {"rx": "Rx", "drug": "Drug", "strength": "Str", "unit": "U", "qty": "Qty", "sig": "Sig"},
    "reading": ["name_mg", "dose", "tablets"], "standing": [["name_mg", "dose", "tablets"]],
    "basis": {"melatonin": ["salt"], "ketotifen": ["base", "salt"], "sildenafil": ["base"]},
    "ingredients": [{"name": "melatonin", "words": ["melatonin"], "powder": "melatonin", "factor": 1},
                    {"name": "ketotifen", "words": ["ketotifen"], "powder": "ketotifen fumarate", "factor": 1.3751},
                    {"name": "sildenafil", "words": ["sildenafil"], "powder": "sildenafil citrate", "factor": 1.4048}],
    "strongest": {"melatonin": 5, "ketotifen": 1, "sildenafil": 20}, "known": {"1": [5, 60], "2": [2.5, 60], "3": [1, 30], "4": [1.5, 60]}}
HEAD = "Rx,Drug,Str,U,Qty,Sig\n"
KNOWN = ("1,MELATONIN TAB,5,MG,60,TAKE 1 TABLET DAILY\n2,MELATONIN TAB,5,MG,60,TAKE 2 TABLETS DAILY\n"
         "3,MELATONIN TAB,1,MG,30,TAKE 1 TABLET DAILY\n4,MELATONIN TAB,3,MG,60,TAKE 2 TABLETS DAILY\n")


def go(new, known=KNOWN, **change):
    return run(HEAD + known + new, copy.deepcopy(CONFIG) | change)


def test_new_order_is_printed_once_and_made_orders_are_skipped():
    r = go("9,SILDENAFIL TAB,20,MG,60,TAKE 2 TABLETS DAILY\n")
    assert len(r["skipped"]) == 4 and not r["held"]
    job = r["print"][0]["job"]
    assert (job["label_mg"], job["tablets"]) == (10, 60)
    assert job["powder_mg_per_tablet"] == pytest.approx(14.048)


@pytest.mark.parametrize("line,rule", [
    ("9,KETOTIFEN TAB,1,MG,60,TAKE 1 TABLET DAILY", "basis:ketotifen"),
    ("9,ASPIRIN TAB,1,MG,60,TAKE 1 TABLET DAILY", "ingredient"),
    ("9,MELATONIN TAB,30,MG,60,TAKE 1 TABLET DAILY", "strongest"),
    ("9,MELATONIN TAB,5,MG,60,TAKE 1-2 TABLETS DAILY", "unreadable"),
    ("9,MELATONIN TAB,5,ML,60,TAKE 1 TABLET DAILY", "unreadable"),
    ("9,MELATONIN TAB,-5,MG,60,TAKE 1 TABLET DAILY", "unreadable"),
    ("9,SILDENAFIL 20 MCG TAB,20,MG,60,TAKE 1 TABLET DAILY", "unit"),
    ("9,MELATONIN/PYRIDOXINE TAB,3,MG,60,TAKE 1 TABLET DAILY", "form"),
    ("9,MELATONIN CREAM,3,MG,60,TAKE 1 TABLET DAILY", "form"),
    ("../9,MELATONIN TAB,5,MG,60,TAKE 1 TABLET DAILY", "rx")])
def test_held(line, rule):
    r = go(line + "\n")
    assert [h["rule"] for h in r["held"]] == [rule] and not r["print"]


def test_order_listed_twice_is_held():
    line = "9,MELATONIN TAB,5,MG,60,TAKE 1 TABLET DAILY\n"
    assert [h["rule"] for h in go(line + line)["held"]] == ["twice", "twice"]


def test_open_reading_holds_only_the_orders_it_touches():
    r = go("8,MELATONIN TAB,5,MG,60,TAKE 1 TABLET DAILY\n9,MELATONIN TAB,5,MG,60,TAKE 2 TABLETS DAILY\n",
           standing=[["name_mg", "dose", "tablets"], ["name_mg", "tablet", "tablets"]])
    assert [p["rx"] for p in r["print"]] == ["8"] and [h["rx"] for h in r["held"]] == ["9"]


# After the update the strength is per tablet: orders 2 and 4 are exported as 2.5 and 1.5
NEW_MEANING = KNOWN.replace("2,MELATONIN TAB,5", "2,MELATONIN TAB,2.5").replace("4,MELATONIN TAB,3", "4,MELATONIN TAB,1.5")


def test_same_columns_new_meaning_stops_everything_and_recovers():
    new = "9,MELATONIN TAB,2,MG,60,TAKE 2 TABLETS DAILY\n"
    r = go(new, NEW_MEANING)
    assert r["stop"] and not r["print"] and [c["rx"] for c in r["known_changed"]] == ["2", "4"]
    assert r["proposal"]["reading"] == ["name_mg", "tablet", "tablets"]
    assert (r["proposal"]["fits_now"], r["proposal"]["fits"]) == (2, 4)
    r = go(new, NEW_MEANING, reading=r["proposal"]["reading"], standing=r["proposal"]["standing"])
    assert not r["stop"] and r["print"][0]["job"]["label_mg"] == 2


def test_one_order_changed_after_it_was_made_is_held_alone():
    r = go("9,MELATONIN TAB,2,MG,60,TAKE 1 TABLET DAILY\n", KNOWN.replace("3,MELATONIN TAB,1,MG,30", "3,MELATONIN TAB,1,MG,90"))
    assert not r["stop"] and [h["rule"] for h in r["held"]] == ["amended"] and len(r["print"]) == 1


def test_missing_column_and_too_few_known_orders_stop():
    assert "Str" in run(HEAD.replace("Str", "Strength") + KNOWN, copy.deepcopy(CONFIG))["stop"]
    assert "Only 0 orders" in go("9,MELATONIN TAB,2,MG,60,TAKE 1 TABLET DAILY\n", "")["stop"]


def test_update_that_no_reading_explains_stops_everything():
    # The strength is exported ten times too high. No reading fits, so no single order may be trusted.
    tenfold = KNOWN.replace(",5,MG", ",50,MG").replace(",1,MG", ",10,MG").replace(",3,MG", ",30,MG")
    r = go("9,MELATONIN TAB,5,MG,60,TAKE 1 TABLET DAILY\n", tenfold)
    assert r["stop"] and not r["print"] and r["proposal"] is None and len(r["known_changed"]) == 4


def test_reading_that_fits_too_few_finished_orders_is_not_offered():
    # Only order 1 fits, and only if the strength were the tablet: one lucky match is no new meaning.
    odd = KNOWN.replace("1,MELATONIN TAB,5,MG,60,TAKE 1", "1,MELATONIN TAB,5,MG,60,TAKE 2").replace(
        ",5,MG,60,TAKE 2 TABLETS DAILY\n3", ",9,MG,60,TAKE 2 TABLETS DAILY\n3").replace(",1,MG", ",10,MG").replace(",3,MG", ",30,MG")
    r = go("", odd)
    assert r["stop"] and r["proposal"] is None


def test_ingredient_without_a_proven_past_order_is_held():
    r = go("9,SILDENAFIL TAB,900,MG,60,TAKE 1 TABLET DAILY\n", strongest={"melatonin": 5})
    assert [h["rule"] for h in r["held"]] == ["unproven"] and not r["print"]


def test_job_names_what_its_strength_is_a_strength_of():
    line = "9,SILDENAFIL TAB,20,MG,60,TAKE 1 TABLET DAILY\n"
    assert go(line)["print"][0]["job"]["ingredient"] == "sildenafil"
    job = go(line, basis={"sildenafil": ["salt"]})["print"][0]["job"]
    assert job["ingredient"] == "sildenafil citrate" and job["powder_mg_per_tablet"] == 20
