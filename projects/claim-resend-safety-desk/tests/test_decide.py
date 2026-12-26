from datetime import datetime, timedelta

import pytest

from resend.decide import decide, merge, npi_ok, scrub
from resend.x12 import FileError, build_277, build_837, build_999, read

T0 = datetime(2026, 3, 6, 17, 0)
C = {"id": "HV1", "patient": "REYES, ANA", "dob": "1980-02-03", "relation": "self", "member_name": "REYES, ANA", "member_dob": "1980-02-03", "member_id": "QX100",
     "payer": "Northfield Health", "payer_id": "NF001", "npi": "1234567893", "service_date": "2026-01-10", "cpt": "99213", "dx": "J069", "charge": "150.00"}


def sent(control=101, record=C, frequency="1", original="", when=T0):
    return read(build_837([(record, frequency, original)], control, when))


def receipt(control=101, when=T0):
    return read(build_999(str(control), 900, when))


def answer(batch, status, number="", message="", when=T0 + timedelta(hours=1)):
    s = batch.submissions[0]
    return read(build_277(s.reference, [(s, status, number, message)], 901, when))


def lookup(control=101, hours=15):
    return read(f"LOOKUP {control:09d} NOT FOUND {(T0 + timedelta(hours=hours)).isoformat(timespec='minutes')}")


def ask(*files, record=C, hours=15, **k):
    return decide(record, merge(list(files)), T0 + timedelta(hours=hours), **k)


def test_a_claim_survives_the_round_trip():
    s = sent().submissions[0]
    assert {k: s.facts[k] for k in C if k != "id"} == {k: v for k, v in C.items() if k != "id"}
    assert (s.control, s.group, s.reference, s.frequency) == ("000000101", "101", "B000000101", "1")
    kid = C | {"patient": "REYES, LUZ", "dob": "2015-05-05", "relation": "dependent"}
    s = sent(record=kid, frequency="7", original="PCN9").submissions[0]
    assert (s.facts["patient"], s.facts["dob"], s.facts["member_dob"], s.original, s.frequency) == ("REYES, LUZ", "2015-05-05", "1980-02-03", "PCN9", "7")


@pytest.mark.parametrize(("files", "action"), [
    ([], "send"),
    (["sent"], "ask"),  # the reply was lost: it may be in
    (["sent", "receipt"], "wait"),
    (["sent", "receipt", "A2:20"], "done"),
    (["sent", "receipt", "A1:19"], "wait"),
    (["sent", "receipt", "A7:164:IL"], "fix"),
    (["sent", "missing"], "send"),
    (["sent", "missing", "receipt"], "wait"),  # it turned up after all
    (["sent", "missing", "A2:20"], "done"),
])
def test_the_resend_rule(files, action):
    batch = sent()
    make = {"sent": batch, "receipt": receipt(), "missing": lookup()}
    got = [make[f] if f in make else answer(batch, f, "PCN1") for f in files]
    assert ask(*got)["action"] == action


def test_not_found_counts_only_after_the_queue_time():
    assert ask(sent(), lookup(hours=1), hours=2)["action"] == "wait"
    assert ask(sent(), lookup(hours=1), hours=5)["action"] == "ask"  # time has passed, so ask again
    assert ask(sent(), lookup(hours=4), hours=5)["action"] == "send"


def test_a_received_file_with_no_claim_answer_becomes_a_question_after_two_days():
    assert ask(sent(), receipt(), hours=47)["action"] == "wait"
    assert ask(sent(), receipt(), hours=48)["action"] == "ask"


def test_a_second_send_does_not_hide_the_first_one():
    first, second = sent(101), sent(102, when=T0 + timedelta(hours=2))
    rejected = answer(second, "A7:164:IL")
    assert ask(first, second, rejected)["action"] == "ask"
    assert ask(first, second, rejected, lookup(101))["action"] == "fix"
    both = [answer(first, "A2:20", "PCN1"), answer(second, "A2:20", "PCN2")]
    d = ask(first, second, *both)
    assert d["action"] == "person"
    assert "PCN1, PCN2" in d["why"]


def test_a_change_after_acceptance_goes_as_a_correction_and_after_rejection_as_new():
    batch = sent()
    changed = C | {"cpt": "99214"}
    d = ask(batch, answer(batch, "A2:20", "PCN1"), record=changed)
    assert (d["action"], d["frequency"], d["original"]) == ("correct", "7", "PCN1")
    d = ask(batch, answer(batch, "A7:454"), record=changed)
    assert (d["action"], d["frequency"], d["original"]) == ("send", "1", "")
    assert ask(batch, answer(batch, "A2:20"), record=changed)["action"] == "person"


def test_a_correction_that_is_accepted_is_not_a_duplicate():
    first, second = sent(101), sent(102, C | {"cpt": "99214"}, "7", "PCN1", T0 + timedelta(hours=3))
    d = ask(first, answer(first, "A2:20", "PCN1"), second, answer(second, "A2:20", "PCN2"), record=C | {"cpt": "99214"})
    assert d["action"] == "done"


def test_a_refused_file():
    refused = read(build_999("101", 900, T0).replace("IK5*A", "IK5*R").replace("AK9*A*1*1*1", "AK9*R*1*1*0"))
    assert ask(sent(), refused)["action"] == "fix"
    ta1 = build_999("7", 900, T0).split("GS*")[0] + "TA1*000000101*260306*1700*R*020~\nIEA*0*000000900~\n"
    assert ask(sent(), read(ta1))["action"] == "fix"


def test_the_filing_limit():
    assert ask(limit_days=60)["left"] == 4  # Jan 10 + 60 days is Mar 11, today is Mar 7
    d = ask(limit_days=30)
    assert d["action"] == "person"
    assert "filing limit passed on 2026-02-09" in d["why"]


def test_an_answer_for_another_file_is_not_taken_for_this_one():
    first, second = sent(101), sent(102)
    d = ask(first, second, answer(first, "A7:164:IL"))
    assert d["action"] == "ask"


def test_faults_seen_before_sending():
    today = T0.date()
    assert scrub(C, today) == []
    assert "another person" in scrub(C | {"member_dob": "1955-01-01"}, today)[0]
    assert "check digit" in scrub(C | {"npi": "1234567890"}, today)[0]
    assert "ICD-10" in scrub(C | {"dx": "J06.9"}, today)[0]
    assert npi_ok("1234567893")
    assert not npi_ok("")


@pytest.mark.parametrize(("text", "says"), [
    ("", "starts with ISA"),
    ("ISA*00*", "at least 106"),
    (build_837([(C, "1", "")], 1, T0)[:-30], "cut off"),
    (build_837([(C, "1", "")], 1, T0).replace("IEA*1*000000001", "IEA*1*000000002"), "not whole"),
    (build_837([(C, "1", "")], 1, T0).replace("ST*837", "ST*835"), "This desk reads"),
    ("LOOKUP 000000101 NOT FOUND 2026-13-01 10:00", "not a date"),
])
def test_bad_files_are_refused_with_a_reason(text, says):
    with pytest.raises(FileError, match=says):
        read(text)


def test_other_separators():
    text = build_837([(C, "1", "")], 5, T0).replace("~\n", "\n").replace("*", "|").replace(":", ">")
    assert read(text).submissions[0].facts["cpt"] == "99213"


def test_the_payers_own_words_are_kept():
    batch = sent()
    d = ask(batch, answer(batch, "A3:21", message="BIRTH DATE DOES NOT MATCH"))
    assert "BIRTH DATE DOES NOT MATCH" in d["why"]


def test_a_voided_claim_goes_to_a_person():
    first, void = sent(101), sent(102, frequency="8", original="PCN1", when=T0 + timedelta(hours=3))
    got = [first, answer(first, "A2:20", "PCN1"), void, answer(void, "A2:20", "PCN2")]
    assert ask(*got)["action"] == "person"
    again = sent(103, when=T0 + timedelta(hours=5))
    assert ask(*got, again, answer(again, "A2:20", "PCN3"))["action"] == "done"


@pytest.mark.parametrize("record", [C, C | {"cpt": "99214"}])
def test_a_duplicate_answer_means_that_the_payer_has_the_claim(record):
    batch = sent()
    dup = answer(batch, "A3:54")
    d = ask(batch, dup, record=record)
    assert d["action"] == "person"
    assert "already has this claim" in d["why"]
    assert ask(batch, dup, sent(102, when=T0 + timedelta(hours=2)), lookup(102), record=record)["action"] == "person"


def test_a_split_claim_was_accepted():
    batch = sent()
    split = answer(batch, "A5:20", "PCN1")
    assert ask(batch, split)["action"] == "done"
    assert ask(batch, split, record=C | {"cpt": "99214"})["action"] == "person"  # it has more than one number now


def test_a_rejected_correction_is_not_sent_again_unchanged():
    first, second = sent(101), sent(102, C | {"dx": "M545"}, "7", "PCN1", T0 + timedelta(hours=3))
    got = [first, answer(first, "A2:20", "PCN1"), second, answer(second, "A7:255")]
    d = ask(*got, record=C | {"dx": "M545"})
    assert d["action"] == "fix"
    assert "A7:255" in d["why"]
    d = ask(*got, record=C | {"dx": "M5450"})
    assert (d["action"], d["frequency"], d["original"]) == ("correct", "7", "PCN1")


def test_the_coverage_of_a_namesake_is_another_persons():
    assert "another person" in scrub(C | {"patient": "REYES, LUZ"}, T0.date())[0]


def test_a_second_insurer_on_one_claim_does_not_reach_the_next_claim():
    text = build_837([(C, "1", "")], 1, T0)
    claim = text[text.index("CLM*"):text.index("\nSE*") + 1]
    other = "SBR*S*18*******CI~\nNM1*IL*1*OTHER*PERSON****MI*ZZ9~\nNM1*PR*2*Second Plan*****PI*SP009~\n"
    two = read(text.replace("LX*1~\n", other + "LX*1~\n").replace("\nSE*", "\n" + claim.replace("HV1", "HV2") + "SE*")).submissions
    assert [(s.claim, s.facts["member_id"], s.facts["payer_id"]) for s in two] == [("HV1", "QX100", "NF001"), ("HV2", "QX100", "NF001")]


def test_a_filing_limit_past_the_calendar_is_no_limit():
    assert ask(record=C | {"service_date": "9999-12-30"}, limit_days=90, checks=False)["left"] is None
