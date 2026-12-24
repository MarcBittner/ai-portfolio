from groundwork.sample import sample
from groundwork.sheets import from_sheets, to_sheets

TEAM = "role,people,weekly cost\nData engineer,2,\"$3,800\"\nML engineer,1,4200"
GROUND = "id\tgroundwork\trole\tweeks\tafter\tin progress\nG1\tLand claims\tData engineer\t5\t\t\nG2\tMatch members\tData engineer\t4\tG1\tyes"
ASKS = ("request,sponsor,value per month,contract value,needed by week,groundwork,data,build,care decision\n"
        "Readmission risk,Care management,\"$38,000\",,20,G1; G2,Paid claims = train; Paid claims = run,ML engineer 4,no")


def test_pasted_tables_become_a_workbook():
    wb, errors, notes = from_sheets(TEAM, GROUND, ASKS, [], {})
    assert errors == []
    r = wb.requests[0]
    assert (r.monthly_value, r.needed_by, r.groundwork, r.build[0].weeks) == (38000, 20, ["G1", "G2"], 4)
    assert [d.use for d in r.data] == ["train", "run"]
    assert wb.groundwork[1].in_progress and wb.team[0].weekly_cost == 3800
    assert "Paid claims" in notes[0]  # no agreement text yet, so silence is assumed


def test_every_bad_cell_is_reported_with_its_row():
    bad = ASKS.replace("ML engineer 4", "ML engineer four").replace("= run", "= sell").replace(",20,", ",soon,")
    wb, errors, _ = from_sheets(TEAM.replace(",2,", ",two,"), GROUND, bad, [], {})
    text = " ".join(errors)
    assert wb is None
    for part in ("Team row 2", "two", "Requests row 2", "soon", "sell", "four"):
        assert part in text


def test_missing_columns_and_empty_tables_are_explained():
    _, errors, _ = from_sheets("role\nX", "", "", [], {})
    assert any("people" in e for e in errors) and any("Requests" in e for e in errors)


def test_a_role_nobody_has_is_reported():
    _, errors, _ = from_sheets(TEAM, GROUND, ASKS.replace("ML engineer 4", "Nurse 4"), [], {})
    assert "Nurse" in " ".join(errors)


def test_the_sample_survives_a_round_trip():
    wb = sample()
    s = to_sheets(wb)
    again, errors, _ = from_sheets(s["team"], s["groundwork"], s["requests"], wb.agreements, wb.settings.model_dump())
    assert errors == [] and again == wb
