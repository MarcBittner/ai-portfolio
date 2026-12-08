from datetime import date

from suitresponse.analysis import analyse
from suitresponse.cases import AS_OF
from suitresponse.extract import extract


def run(text):
    return analyse(extract(text), date.fromisoformat(AS_OF))


def applies(a):
    return {d["id"] for d in a["defences"] if d["status"] == "applies"}


def test_clean_case(clean):
    a = run(clean)
    assert a["deadline"]["date"] == "2027-01-04" and a["deadline"]["days_left"] == 28 and a["deadline"]["rolled"]
    assert applies(a) == {"D-GENERAL", "D-SOL", "D-STANDING", "D-VALIDATION", "D-AMOUNT"}
    assert a["escalations"] == [] and not a["needs_reviewer"]
    assert "$3,418.62" in a["draft"] and "January 4, 2027" in a["draft"]


def test_messy_case_escalates(messy):
    a = run(messy)
    assert a["needs_reviewer"]
    assert [e["id"] for e in a["escalations"]] == ["E-LOW-CONFIDENCE"]
    assert a["deadline"]["service_extra_days"] == 10 and a["deadline"]["date"] == "2027-01-04"


def test_urgent_deadline_is_escalated(clean):
    a = analyse(extract(clean), date(2027, 1, 1))
    esc = {e["id"]: e for e in a["escalations"]}
    assert esc["E-DEADLINE"]["urgent"]


def test_unsupported_state_has_no_deadline():
    a = run("JUSTICE COURT, NYE COUNTY, NV\nTotal amount claimed: $900.00\nDate served: 2026-12-01. Handed personally.")
    assert a["deadline"] is None and "E-JURISDICTION" in {e["id"] for e in a["escalations"]}


def test_high_amount_and_bankruptcy():
    a = run(
        "COUNTY COURT, TX\nTotal amount claimed: $20,000.00\nDate served: 2026-12-01. Handed personally.\nChapter 7 bankruptcy filed."
    )
    assert {"E-HIGH-AMOUNT", "E-BANKRUPTCY"} <= {e["id"] for e in a["escalations"]}


def test_sol_needs_info_without_last_payment():
    a = run("COUNTY COURT, TX\nTotal amount claimed: $900.00\nDate served: 2026-12-01. Handed personally.")
    assert next(d for d in a["defences"] if d["id"] == "D-SOL")["status"] == "needs_info"


def test_venue_defence_when_states_differ():
    a = run(
        "COUNTY COURT, TX\nDefendant: A B, 1 Main St, Albany, NY 12207\nTotal amount claimed: $900.00\nDate served: 2026-12-01."
    )
    assert "D-VENUE" in applies(a)
