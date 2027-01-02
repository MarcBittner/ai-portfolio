from duedates.matter import lines_for


def test_the_five_dates_of_the_sample_case():
    got = [(line["event"], line["day"], line["status"]) for line in lines_for([])]
    assert got == [
        ("admissions_answer", "2027-02-16", "settled"),
        ("expert_names", "2027-03-16", "settled"),
        ("discovery_close", "2027-04-30", "settled"),
        ("pretrial_lists", "2027-05-14", "settled"),
        ("trial", "2027-06-14", "settled"),
    ]


def test_trial_moved_to_august_moves_three_and_keeps_two():
    got = {line["event"]: line["day"] for line in lines_for(["trial_moved"])}
    assert got == {
        "admissions_answer": "2027-02-16",
        "expert_names": "2027-05-11",
        "discovery_close": "2027-04-30",
        "pretrial_lists": "2027-07-09",
        "trial": "2027-08-09",
    }


def test_an_agreement_between_lawyers_moves_only_the_answers():
    before = {line["event"]: line["fingerprint"] for line in lines_for([])}
    after = lines_for(["extension"])
    assert [line["event"] for line in after if line["fingerprint"] != before[line["event"]]] == ["admissions_answer"]
    assert after[0]["day"] == "2027-03-02"


def test_a_guess_that_june_may_slip_moves_nothing():
    assert lines_for(["june_may_slip"]) == lines_for([])
