from suitresponse.extract import extract, parse_date


def test_clean_summons_is_read_with_high_confidence(clean):
    f = extract(clean)
    assert f["state"].value == "CA" and f["amount"].value == "3418.62"
    assert f["served_date"].value == "2026-12-02" and f["service_method"].value == "personal"
    assert f["plaintiff_type"].value == "debt_buyer"
    assert f["last_payment"].value == "2021-03-14"
    assert all(f[k].confidence >= 0.9 for k in ("state", "amount", "served_date"))
    assert f["assignment_attached"].value == "no" and f["itemized_attached"].value == "no"


def test_messy_summons_is_read_with_doubt(messy):
    f = extract(messy)
    assert f["amount"].value == "1950.00" and f["amount"].confidence < 0.5
    assert f["served_date"].value == "2026-12-03" and f["served_date"].confidence < 0.6
    assert f["service_method"].value == "substitute"
    assert f["last_payment"].value == "2019-06-02"


def test_fee_figures_are_not_taken_as_the_claim():
    f = extract("COUNTY COURT, TX\nThe sum of $2,000.00 is demanded. Filing fee $85.00. Attorney fees $340.00.")
    assert f["amount"].value == "2000.00" and f["amount"].confidence == 0.7


def test_missing_values_are_reported_not_invented():
    f = extract("Some letter with nothing in it")
    assert f["state"].value is None and f["amount"].value is None and f["served_date"].value is None
    assert f["amount"].confidence == 0.0


def test_date_formats():
    assert parse_date("Dec. 3rd, 2026")[0].isoformat() == "2026-12-03"
    assert parse_date("3 December 2026")[0].isoformat() == "2026-12-03"
    assert parse_date("12/25/2026") == (parse_date("2026-12-25")[0], False)
    assert parse_date("12/03/2026")[1] is True
