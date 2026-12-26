"""Cases worked out by hand. Weights are what a pharmacist would write down, not output of the app."""
import pytest

from doseproof.prove import prove
from doseproof.reading import Unreadable, rows_of, tablets_per_dose

COLS = {"rx": "Rx", "drug": "Drug", "strength": "Str", "unit": "U", "qty": "Qty", "sig": "Sig"}
WCOLS = {"rx": "Rx", "weighed": "mg", "units": "Made", "potency": "", "dilution": ""}
ING = """name,words in the drug name,powder weighed,powder per 1 of name
melatonin,melatonin,melatonin,1
sildenafil,sildenafil,sildenafil citrate,1.4048
naltrexone,naltrexone;ldn,naltrexone hydrochloride,1.1068
liothyronine,liothyronine;t3,liothyronine sodium,1.0338
"""
DRAFT = {"unit": "mg", "strength": "tablet", "qty": "tablets", "basis": {}}


def case(orders, made, rules=None, answers=None, tolerance=3.0, wcols=WCOLS, aside=()):
    export = "Rx,Drug,Str,U,Qty,Sig\n" + "\n".join(orders)
    head = "Rx,mg,Made\n" if wcols["units"] else "Rx,mg\n"
    r = DRAFT | (rules or {})
    return prove(export, head + "\n".join(made), ING, COLS, wcols, r, answers or {}, tolerance, list(aside))


def rule(result, name):
    return next(r for r in result["rules"] if r["id"] == name)


# 3 mg x 30 tablets = 90 mg, 5% extra = 94.5 mg
MEL = [("M1,MELATONIN TAB,3,MG,30,TAKE 1 TABLET AT BEDTIME", "M1,94.5,30"),
       ("M2,MELATONIN TAB,5,MG,60,TAKE 1 TABLET AT BEDTIME", "M2,315,60"),
       ("M3,MELATONIN TAB,1,MG,30,TAKE 1 TABLET AT BEDTIME", "M3,31.5,30")]


def split(pairs):
    return [p[0] for p in pairs], [p[1] for p in pairs]


def test_sildenafil_written_as_base_but_sent_as_citrate_is_29_percent_weak():
    # 20 mg sildenafil x 30 x 1.4048 x 1.05 = 885.0 mg citrate. Sent as 20 mg citrate it holds 20 / 1.4048 = 14.2 mg.
    sil = [(f"S{n},SILDENAFIL TAB,20,MG,30,TAKE 1 TABLET DAILY", f"S{n},885,30") for n in range(3)]
    r = case(*split(MEL + sil))
    row = next(o for o in r["orders"] if o["rx"] == "S0")
    assert row["status"] == "wrong" and row["ratio"] == pytest.approx(1 / 1.4048, abs=0.01)
    b = rule(r, "basis:sildenafil")
    assert b["best"] == "base" and b["state"] == "settled"
    assert [o["fits"] for o in b["options"]] == [6, 3]  # base, then salt
    assert r["extra_percent"] in (4, 5, 6)
    assert case(*split(MEL + sil), rules={"basis": {"sildenafil": "base"}})["wrong"] == 0


def test_blank_unit_is_a_thousandfold_error():
    # 7.5 mcg x 100 = 0.75 mg, x 1.0338 x 1.05 = 0.8141 mg
    t3 = [(f"T{n},LIOTHYRONINE 7.5 MCG TAB,7.5,,100,TAKE 1 TABLET DAILY", f"T{n},0.8141,100") for n in range(2)]
    r = case(*split(MEL + t3))
    assert r["wrong"] == 2 and r["worst"]["ratio"] == pytest.approx(1000, rel=0.05)
    assert rule(r, "unit")["best"] == "name_mg" and rule(r, "unit")["state"] == "settled"


def test_salt_question_smaller_than_the_weighing_error_stays_open_and_a_finer_balance_closes_it():
    t3 = [(f"T{n},LIOTHYRONINE TAB,7.5,MCG,100,TAKE 1 TABLET DAILY", f"T{n},0.8141,100") for n in range(3)]
    assert rule(case(*split(MEL + t3)), "basis:liothyronine")["state"] == "open"
    assert rule(case(*split(MEL + t3), tolerance=1.0), "basis:liothyronine")["state"] == "settled"


def test_one_order_is_not_enough_to_settle_a_rule():
    one = [("S1,SILDENAFIL TAB,20,MG,30,TAKE 1 TABLET DAILY", "S1,885,30")]
    b = rule(case(*split(MEL + one)), "basis:sildenafil")
    assert b["best"] == "base" and b["state"] == "open"


def test_extra_powder_can_hide_the_salt():
    # Only naltrexone: 10.7% extra on the salt weighs the same as the base with none. Nothing else fixes the extra.
    ldn = [(f"N{n},NALTREXONE TAB,4.5,MG,100,TAKE 1 TABLET DAILY", f"N{n},498,100") for n in range(5)]
    assert rule(case(*split(ldn)), "basis:naltrexone")["state"] == "open"
    # The melatonin orders show 5% extra, and then 498 = 450 x 1.1068 x 1.0 no longer fits with it.
    both = [(o, m) for o, m in MEL] + [(f"N{n},NALTREXONE TAB,4.5,MG,100,TAKE 1 TABLET DAILY", f"N{n},472.5,100") for n in range(3)]
    b = rule(case(*split(both)), "basis:naltrexone")
    assert b["best"] == "salt" and b["state"] == "settled"


def test_same_powder_different_tablets_without_a_count():
    # 5 mg, take 2, 60: either 60 tablets of 5 mg or 120 of 2.5 mg. Both weigh 300 mg.
    cols = WCOLS | {"units": ""}
    two = [(f"D{n},MELATONIN TAB,5,MG,60,TAKE 2 TABLETS DAILY", f"D{n},315") for n in range(3)]
    plain = [(o, m.rsplit(",", 1)[0]) for o, m in MEL]
    r = case(*split(plain + two), wcols=cols)
    assert rule(r, "strength")["state"] == "open" and rule(r, "qty")["state"] == "open"
    # One answer from the pharmacist settles both.
    r = case(*split(plain + two), wcols=cols, answers={"strength": "tablet"})
    assert rule(r, "strength")["state"] == "answered" and rule(r, "qty")["state"] == "settled"
    # With the count on the worksheet nobody has to ask.
    r = case(*split(MEL + [(o, m + ",60") for o, m in two]))
    assert rule(r, "strength")["state"] == "settled"


def test_answer_against_the_weighings_is_said():
    sil = [(f"S{n},SILDENAFIL TAB,20,MG,30,TAKE 1 TABLET DAILY", f"S{n},885,30") for n in range(3)]
    r = case(*split(MEL + sil), rules={"basis": {"sildenafil": "salt"}}, answers={"basis:sildenafil": "salt"})
    assert rule(r, "basis:sildenafil")["against"] == 3
    assert r["verdict"] == "stop"


def test_an_order_no_reading_explains_is_a_question_not_a_vote():
    odd = [("M9,MELATONIN TAB,5,MG,30,TAKE 1 TABLET AT BEDTIME", "M9,236.3,30")]  # 7.5 mg was made
    r = case(*split(MEL + odd))
    row = next(o for o in r["orders"] if o["rx"] == "M9")
    assert row["status"] == "unexplained" and row["made"] == "30 x 7.5 mg"
    assert r["wrong"] == 0 and r["verdict"] == "part"
    assert case(*split(MEL + odd), aside=["M9"])["verdict"] == "go"


def test_a_reading_that_explains_too_few_orders_is_red():
    # The quantity column was taken for the strength, so no order fits. That is no list of questions for the pharmacist.
    wrong = [(o.replace(",3,MG", ",30,MG").replace(",5,MG", ",60,MG").replace(",1,MG", ",31,MG"), m) for o, m in MEL]
    r = case(*split(wrong))
    assert r["lost"] and r["verdict"] == "stop" and not r["questions"]
    assert not case(*split(MEL))["lost"]


def test_rows_name_the_powder_where_the_number_alone_looks_right():
    sil = [(f"S{n},SILDENAFIL TAB,20,MG,30,TAKE 1 TABLET DAILY", f"S{n},885,30") for n in range(3)]
    row = next(o for o in case(*split(MEL + sil))["orders"] if o["rx"] == "S0")
    assert (row["made"], row["would"]) == ("30 x 20 mg sildenafil", "30 x 20 mg sildenafil citrate")


def test_potency_and_dilution():
    # 90 tablets of 10 mcg = 0.9 mg, x 1.0338 x 1.05 = 0.97695 mg, lot 98.5% pure = 0.99183, 1:1000 powder = 991.83 mg
    export = "Rx,Drug,Str,U,Qty,Sig\n" + "\n".join(f"T{n},LIOTHYRONINE TAB,10,MCG,90,TAKE 1 TABLET DAILY" for n in range(3))
    export += "\n" + "\n".join(MEL[n][0] for n in range(3))
    made = "Rx,mg,Made,Pot,Dil\n" + "\n".join(f"T{n},991.8,90,98.5,1:1000" for n in range(3))
    made += "\n" + "\n".join(MEL[n][1] + ",100,1" for n in range(3))
    both = WCOLS | {"potency": "Pot", "dilution": "Dil"}
    r = prove(export, made, ING, COLS, both, DRAFT, {}, 3.0, [])
    assert r["same"] == 6
    r = prove(export, made, ING, COLS, both | {"dilution": ""}, DRAFT, {}, 3.0, [])
    assert r["same"] == 3  # without the dilution a thousand times too much powder was weighed


def test_first_draft_of_sample_site_counts():
    """The wrong orders are picked from the file by eye rules here, not by the prover."""
    from doseproof.main import sample
    s = sample("one")
    rows = {r["RxNo"]: r for r in rows_of(s["past"])[1]}
    expect = set()
    for rx, r in rows.items():
        many = "2 TABLETS" in r["SigText"] or "3 TABLETS" in r["SigText"] or "TWO TABLETS" in r["SigText"]
        blank_mcg = not r["StrUnit"] and "MCG" in r["DrugDescription"]
        if many or blank_mcg or "SILDENAFIL" in r["DrugDescription"] or "KETOTIFEN" in r["DrugDescription"]:
            expect.add(rx)
    cols = {"rx": "RxNo", "drug": "DrugDescription", "strength": "Strength", "unit": "StrUnit", "qty": "QtyDisp", "sig": "SigText"}
    w = {"rx": "RxNo", "weighed": "PowderWeighed_mg", "units": "TabletsMade", "potency": "PotencyPct", "dilution": "Dilution"}
    r = prove(s["past"], s["sheets"], s["ingredients"], cols, w, DRAFT, {}, 3.0, [])
    assert {o["rx"] for o in r["orders"] if o["status"] == "wrong"} == expect
    fixed = prove(s["past"], s["sheets"], s["ingredients"], cols, w, r["suggested"], {}, 3.0, [])
    assert (fixed["wrong"], fixed["same"], fixed["unexplained"]) == (0, 41, 1)


@pytest.mark.parametrize("sig,n", [
    ("TAKE 2 TABLETS TWICE DAILY", 2), ("TAKE ONE TABLET AT BEDTIME", 1), ("1/2 TABLET DAILY", 0.5), ("TAKE 1.5 TABS", 1.5),
    ("TAKE 2 TABLETS IN THE MORNING AND 1 AT NIGHT", None), ("TAKE 1-2 TABLETS DAILY", None), ("USE AS DIRECTED", None),
    ("TAKE 1 OR 2 TABLETS", None), ("TAKE 10 MG (2 TABLETS) DAILY", 2), ("TAKE 0 TABLETS", None), ("TAKE 1/0 TABLET", None)])
def test_directions(sig, n):
    assert tablets_per_dose(sig) == n


@pytest.mark.parametrize("text", ["", "one line", "a,b", "a,a\n1,2", "a,b\n1", "a,b\n1,2,3", "\0\0"])
def test_bad_files_are_refused_in_words(text):
    with pytest.raises(Unreadable):
        rows_of(text)
