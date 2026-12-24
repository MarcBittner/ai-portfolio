from podplan.dispense import check_file

HEAD = "dispense_id,patient_key,ndc,ship_date,units\n"
STOCK = "ndc,opening_units,received_units\n90001-0010-01,10,60\n90001-0020-01,0,30\n"


def run(rows, count, units, stock=STOCK):
    return check_file(HEAD + rows, stock, count, units)


def failed(result):
    return {c["id"] for c in result["checks"] if not c["passed"]}


def test_a_file_that_agrees_with_its_control_totals_and_stock_is_accepted():
    r = run("1,p1,90001-0010-01,2027-03-01,30\n2,p2,90001-0020-01,2027-03-01,30\n", 2, 60)
    assert r["accepted"] and failed(r) == set()


def test_missing_rows_show_in_count_and_units():
    r = run("1,p1,90001-0010-01,2027-03-01,30\n", 2, 60)
    assert failed(r) == {"rows", "units"}
    assert "1 row" in r["checks"][0]["found"] and "2" in r["checks"][0]["expected"]


def test_a_pharmacy_cannot_dispense_more_than_it_had():
    # 10 opening + 60 received = 70. Three fills of 30 = 90: 20 too many, though the control totals agree.
    rows = "".join(f"{i},p{i},90001-0010-01,2027-03-0{i},30\n" for i in (1, 2, 3))
    r = run(rows, 3, 90)
    assert failed(r) == {"stock"}
    row = next(c for c in r["checks"] if c["id"] == "stock")["rows"][0]
    assert (row["available"], row["dispensed"], row["too_many"]) == (70, 90, 20)


def test_duplicates_missing_keys_and_unknown_products():
    r = run("1,p1,90001-0010-01,2027-03-01,30\n1,p1,90001-0010-01,2027-03-01,30\n"
            "3,,90001-0020-01,2027-03-01,5\n4,p4,99999-0000-00,2027-03-01,5\n", 4, 70)
    assert failed(r) == {"duplicates", "patient", "product"}


def test_a_resubmitted_copy_is_what_breaks_stock():
    r = run("1,p1,90001-0020-01,2027-03-01,30\n1,p1,90001-0020-01,2027-03-01,30\n", 2, 60)
    assert failed(r) == {"duplicates", "stock"}


def test_wrong_input_is_named_by_line():
    for text, word in [("", "empty"), ("a,b\n1,2\n", "dispense_id"),
                       (HEAD + "1,p1,90001-0010-01,2027-03-01,many\n", "line 2"),
                       (HEAD + "1,p1,90001-0010-01\n", "line 2"),
                       (HEAD + "1,p1,90001-0010-01,03/01/2027,30\n", "line 2")]:
        r = check_file(text, STOCK, 1, 30)
        assert not r["accepted"] and word in r["error"], text


def test_sql_in_a_cell_is_only_text():
    r = run("1');DROP TABLE dispense;--,p1,90001-0010-01,2027-03-01,30\n", 1, 30)
    assert r["accepted"]
