"""Cases worked out by hand for the parser, the readings, the proof, the search and the ledger."""
import pytest

from fileproof import ledger, parse, reading, search
from fileproof.sample import files


def money(text, mark, unit, ccy):
    return parse.to_minor(parse.number(text, mark), unit, ccy)


# --- numbers and dates ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,mark,want", [
    ("1.234,56", ",", "1234.56"), ("1,234.56", ".", "1234.56"), ("12,50-", ",", "-12.50"), ("(7.00)", ".", "-7.00"),
    ("1.234", ",", "1234"), ("1.234", ".", "1.234"), ("+5", ".", "5"), ("1 234,5", ",", "1234.5")])
def test_numbers(text, mark, want):
    assert str(parse.number(text, mark)) == want


@pytest.mark.parametrize("text,mark", [("1.23,4", ","), ("12.50", ","), ("", "."), ("abc", "."), ("1e5", "."), ("NaN", "."), ("--5", ".")])
def test_not_numbers(text, mark):
    assert parse.number(text, mark) is None


def test_units_follow_the_currency():
    # 4800 in the file: 48.00 euro as hundredths, 4,800 yen in the currency's own smallest unit, 48 yen as hundredths
    assert money("4800", ",", "iso", "EUR") == 4800
    assert money("4800", ",", "iso", "JPY") == 4800
    assert money("4800", ",", "hundredth", "JPY") == 48
    assert money("4850", ",", "hundredth", "JPY") is None  # half a yen does not exist
    assert money("1.234", ".", "major", "KWD") == 1234
    assert money("1.234", ".", "major", "EUR") is None  # a tenth of a cent does not exist
    assert money("12,5", ",", "iso", "EUR") is None


def test_dates():
    assert parse.day("03/04/2026", "dmy") == "2026-04-03"
    assert parse.day("03/04/2026", "mdy") == "2026-03-04"
    assert parse.day("2026-04-03T10:00:00", "ymd") == "2026-04-03"
    assert parse.day("31.02.2026", "dmy") is None
    assert parse.day("13/04/2026", "mdy") is None


def test_table_reads_the_separator_and_rejects_ragged_lines():
    t = parse.table('a;b\n1;"x;y"\n')
    assert t["header"] == ["a", "b"] and t["rows"] == [["1", "x;y"]]
    with pytest.raises(ValueError, match="Line 3"):
        parse.table("a,b\n1,2\n1,2,3\n")
    with pytest.raises(ValueError, match="twice"):
        parse.table("a,a\n1,2\n")


# --- the first proposal -----------------------------------------------------------------------------------------------

def test_columns_are_found_in_german_and_english():
    f = files()[0]
    r = reading.propose(parse.table(f["text"]))
    assert r["columns"] == {"id": "Vorgang", "reference": "Referenz", "date": "Buchungstag", "type": "Art", "merchant": "Haendler",
                            "currency": "Whg", "amount": "Betrag", "fee": "Gebuehr", "status": "Status"}
    e = parse.table("txn_id,order_ref,settlement_date,type,amount,currency,fee,state\n1,A,2026-04-01,refund,5.00,EUR,0.10,declined\n")
    r = reading.propose(e)
    assert r["columns"]["id"] == "txn_id" and r["columns"]["date"] == "settlement_date" and r["columns"]["status"] == "state"
    assert r["types"] == {"refund": "out"} and r["statuses"] == {"declined": "not"}


# --- a small file with every trap ---------------------------------------------------------------------------------------

HEAD = "id,ref,date,type,ccy,amount,fee,status\n"
SMALL = HEAD + "1,A,2026-04-01,sale,EUR,1000,30,settled\n2,B,2026-04-01,refund,EUR,400,0,settled\n" \
    "3,C,2026-04-01,sale,JPY,5050,50,settled\n4,D,2026-04-01,sale,EUR,700,0,declined\n"
# by hand: EUR 10.00 - 0.30 - 4.00 = 5.70.  JPY 5050 - 50 = 5000
ADVICE = "date,currency,total\n2026-04-01,EUR,5.70\n2026-04-01,JPY,5000\n"
RIGHT = {"unit": "iso", "sign": "type", "fee": "subtract", "rows": "settled", "repeats": "keep"}


def ready(text=SMALL, advice=ADVICE, change=None, loads=()):
    r = {**reading.propose(parse.table(text)), **(change or {})}
    return ledger.check([dict(x) for x in loads], {"name": "f", "text": text, "advice": advice}, r)


def test_the_right_reading_closes_every_total():
    c = ready(change=RIGHT)
    assert [(t["currency"], t["file"], t["advice"], t["gap"]) for t in c["totals"]] == [("EUR", "5.70", "5.70", "0.00"), ("JPY", "5000", "5000", "0")]
    assert c["state"] == "ready"


def test_a_wrong_sign_shows_its_gap_and_the_row_that_explains_it():
    c = ready(change={**RIGHT, "sign": "written"})
    eur = c["totals"][0]
    assert c["state"] == "off" and eur["gap"] == "8.00"  # 13.70 against 5.70
    assert eur["hints"] == ["Line 3 (2): 4.00 counted with the wrong sign gives this gap."]


def test_yen_as_hundredths_cannot_pass():
    c = ready(change={**RIGHT, "unit": "hundredth"})
    assert c["state"] == "unread" and "Line 4" in c["problems"][0]


def test_unknown_words_must_be_decided_by_a_person():
    text = SMALL.replace("refund", "zork")
    c = ready(text, change=RIGHT)
    assert c["state"] == "unread" and "zork" in c["problems"][0]


def test_search_finds_the_one_reading():
    t = {"name": "f", "text": SMALL, "advice": ADVICE}
    s = search.search([], t, reading.propose(parse.table(SMALL)))
    assert len(s["found"]) == 1
    assert {k: s["found"][0]["reading"][k] for k in RIGHT} == RIGHT
    assert s["tried"] >= 96


def test_two_readings_that_both_close_are_reported_with_the_rows_they_differ_in():
    # A second capture of order A (5) and a declined sale (4), both 7.00: leave out either one and the total is the same.
    text = SMALL + "5,A,2026-04-01,sale,EUR,700,0,settled\n"
    advice = ADVICE.replace("5.70", "12.70")
    s = search.search([], {"name": "f", "text": text, "advice": advice}, reading.propose(parse.table(text)))
    assert len(s["found"]) == 2
    assert [d["line"] for d in s["differ"]] == [5, 6]
    c = ready(text, advice, RIGHT)
    assert c["state"] == "ask"
    assert ready(text, advice, {**RIGHT, "confirmed": True})["state"] == "ready"


def test_nothing_closes_when_the_advice_is_wrong():
    s = search.search([], {"name": "f", "text": SMALL, "advice": ADVICE.replace("5.70", "9.99")}, reading.propose(parse.table(SMALL)))
    assert s["found"] == [] and s["closest"]["closed"] == 1 and s["closest"]["of"] == 2


# --- the ledger ---------------------------------------------------------------------------------------------------------

def load(text, advice, change=RIGHT):
    return {"name": "f", "text": text, "advice": advice, "reading": {**reading.propose(parse.table(text)), **change}}


def test_loading_posts_once():
    one = load(SMALL, ADVICE)
    first = ledger.load([], one)
    assert (first["posted"], first["already"], first["left_out"]) == (3, 0, 1)
    again = ledger.load([one], one)
    assert (again["posted"], again["already"]) == (0, 3)
    assert again["balances"] == first["balances"]


def test_a_file_that_does_not_close_is_not_loaded():
    with pytest.raises(ledger.Refused):
        ledger.load([], load(SMALL, ADVICE, {**RIGHT, "fee": "ignore"}))


def test_a_resent_row_with_another_amount_stops_the_file():
    one = load(SMALL, ADVICE)
    text = HEAD + "1,A,2026-04-01,sale,EUR,1100,30,settled\n9,E,2026-04-02,sale,EUR,500,0,settled\n"
    c = ready(text, "date,currency,total\n2026-04-02,EUR,5.00\n", RIGHT, [one])
    assert c["state"] == "unread" and "Line 2" in c["problems"][0] and "already in the ledger" in c["problems"][0]


def test_rows_of_a_day_without_an_advice_need_to_be_in_the_ledger_already():
    text = HEAD + "1,A,2026-04-01,sale,EUR,1000,30,settled\n9,E,2026-04-02,sale,EUR,500,0,settled\n"
    advice = "date,currency,total\n2026-04-02,EUR,5.00\n"
    assert ready(text, advice, RIGHT, [load(SMALL, ADVICE)])["state"] == "ready"
    alone = ready(text, advice, RIGHT)
    assert alone["state"] == "off" and alone["totals"][0]["advice"] is None


def test_the_same_number_twice_with_other_content_stops_the_file():
    c = ready(SMALL + "1,A,2026-04-01,sale,EUR,2000,30,settled\n", change=RIGHT)
    assert c["state"] == "unread" and "Line 6" in c["problems"][0]


def test_an_exact_repeat_counts_once():
    assert ready(SMALL + "1,A,2026-04-01,sale,EUR,1000,30,settled\n", change=RIGHT)["state"] == "ready"


# --- the sample's own story ---------------------------------------------------------------------------------------------

def test_the_guided_path():
    one, two = files()
    r = reading.propose(parse.table(one["text"]))
    c = ledger.check([], one, r)
    assert c["state"] == "off" and c["closed"] == 0 and len(c["totals"]) == 6
    s = search.search([], one, r)
    assert s["tried"] == 288 and len(s["found"]) == 2
    assert [(d["id"], d["counts"]) for d in s["differ"]] == [("70442", ["40.00", None]), ("70443", [None, "40.00"])]
    right = next(f["reading"] for f in s["found"] if f["reading"]["rows"] == "settled")
    assert ledger.check([], one, right)["state"] == "ask"
    done = {**one, "reading": {**right, "confirmed": True}}
    got = ledger.load([], done)
    assert (got["posted"], got["left_out"]) == (31, 1)
    # EUR of 1 April, added by hand from the file: 571.05
    assert ledger.check([], one, right)["totals"][0]["file"] == "571.05"

    carried = reading.carry(right, parse.table(two["text"]))
    c = ledger.check([done], two, carried)
    assert c["state"] == "unread"
    assert any("Bruttobetrag" in x for x in c["changes"]) and any("Rückbelastung" in x for x in c["changes"])
    s = search.search([done], two, carried)
    assert len(s["found"]) == 1 and s["found"][0]["reading"]["unit"] == "major"
    got = ledger.load([done], {**two, "reading": s["found"][0]["reading"]})
    assert (got["posted"], got["already"], got["left_out"]) == (22, 3, 1)


def test_the_differing_rows_say_why_a_reading_leaves_them_out():
    one = files()[0]
    s = search.search([], one, reading.propose(parse.table(one["text"])))
    assert [d["why"] for d in s["differ"]] == [["", "order reference seen before"], ['status "abgelehnt" is not settled', ""]]


# --- words nobody has explained yet -------------------------------------------------------------------------------------

@pytest.mark.parametrize("column,word,shown", [("type", "zork", "zork"), ("status", "", "(empty)")])
def test_a_file_with_an_unknown_word_opens_even_when_its_totals_match(column, word, shown):
    text = f"id,date,{column},currency,amount\n1,2026-04-01,{word},EUR,5.00\n"
    c = ready(text, "date,currency,total\n2026-04-01,EUR,5.00\n")
    assert c["closed"] == 1 and c["state"] == "unread" and shown in c["problems"][0]


def test_long_text_is_not_taken_for_a_type():
    t = parse.table(f"id,date,type,currency,amount\n1,2026-04-01,{'z' * 300},EUR,5.00\n")
    assert "type" not in reading.propose(t)["columns"]
    with pytest.raises(ValueError, match="too long"):
        reading.vocabulary(t, {"type": "type"})


def test_a_rule_that_differs_from_the_last_file_is_named():
    one, two = files()
    found = search.search([], one, reading.propose(parse.table(one["text"])))["found"]
    every_status = next(f["reading"] for f in found if f["reading"]["rows"] == "all")
    done = {**one, "reading": {**every_status, "confirmed": True}}
    now = search.search([done], two, reading.carry(every_status, parse.table(two["text"])))["found"][0]["reading"]
    changes = ledger.check([done], two, now)["changes"]
    assert 'Rule changed: "Only settled rows count". Last file: "Rows of each status count".' in changes
