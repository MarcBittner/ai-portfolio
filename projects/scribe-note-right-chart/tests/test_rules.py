"""Each case is worked out by hand in its comment. One clinic, one day, Los Angeles time (UTC-8)."""
import pytest

from rightchart.engine import BadInput, Settings, advise, load, replay, verdict
from rightchart.repair import send

GOOD = Settings(visit_field="SCH-2/PV1-19", clinician_field="AIP-3", no_pick="only_one", window=45, zone="America/Los_Angeles")
HEAD = "recording_id,clinician_id,started_at,minutes,patient_mrn,signed,note\n"
VHEAD = "visit_number,account_number,patient_mrn,start,recording_id\n"


def siu(event, visit, account, mrn, slot, clinician, attending=None, sent="202701110600", placer=""):
    return "\n".join([
        f"MSH|^~\\&|SCHED|CLINIC|SCRIBE|CLINIC|{sent}||SIU^{event}|{visit}{event}|T|2.5.1",
        f"SCH|{placer}|{visit}|||||||||^^^{slot}",
        f"PID|1||{mrn}^^^CL^MR||Test^{mrn}" + "|" * 13 + f"{account}",
        f"PV1|1|O|||||{attending or clinician}^Doc||||||||||||{account}",
        f"AIP|1||{clinician}^Doc|||{slot}",
    ])


def adt_a04(account, mrn, arrived, attending, sent):
    return "\n".join([
        f"MSH|^~\\&|REG|CLINIC|SCRIBE|CLINIC|{sent}||ADT^A04|{account}A04|T|2.5.1",
        f"PID|1||{mrn}^^^CL^MR||Walk^In" + "|" * 13 + f"{account}",
        f"PV1|1|O|||||{attending}^Doc||||||||||||{account}" + "|" * 25 + arrived,
    ])


def merge(survivor, old, sent):
    return f"MSH|^~\\&|REG|CLINIC|SCRIBE|CLINIC|{sent}||ADT^A40|m{old}|T|2.5.1\nPID|1||{survivor}^^^CL^MR\nMRG|{old}^^^CL^MR"


def run(feed, recs, visits, settings=GOOD):
    return replay(load("\n".join(feed), HEAD + "\n".join(recs), VHEAD + "\n".join(visits)), settings)


def outcomes(result):
    return {n["id"]: n["outcome"] for n in result["notes"]}


TWO = [siu("S12", "701", "501", "11", "202701110900", "P1"), siu("S12", "702", "502", "22", "202701110930", "P1")]
TWO_LIST = ["701,501,11,2027-01-11T09:00,A", "702,502,22,2027-01-11T09:30,B"]


def test_picked_patient_files_on_that_visit():
    r = run(TWO, ["A,P1,2027-01-11T17:20:00Z,10,11,,"], TWO_LIST)  # 09:20 local: both slots fit, the pick decides
    assert outcomes(r) == {"A": "right"}


def test_nearest_slot_puts_a_late_note_in_the_next_patients_chart():
    # 09:20 local, truth is the 09:00 patient (20 min away); the 09:30 slot is 10 min away.
    rec = ["A,P1,2027-01-11T17:20:00Z,10,,,"]
    assert outcomes(run(TWO, rec, TWO_LIST, GOOD.model_copy(update={"no_pick": "nearest"}))) == {"A": "wrong_patient"}
    held = run(TWO, rec, TWO_LIST)
    assert outcomes(held) == {"A": "held"}
    assert "2 visits fit" in held["notes"][0]["why"]


def test_a_narrow_window_hides_the_doubt_and_files_wrong():
    # Window 15: only the 09:30 slot is left, so "only one fits" is true and wrong.
    r = run(TWO, ["A,P1,2027-01-11T17:20:00Z,10,,,"], TWO_LIST, GOOD.model_copy(update={"window": 15}))
    assert outcomes(r) == {"A": "wrong_patient"}


def test_window_edge_is_inclusive():
    rec = ["A,P1,2027-01-11T17:45:00Z,10,11,,"]  # 09:45 local, 45 minutes after the slot
    assert outcomes(run(TWO, rec, TWO_LIST)) == {"A": "right"}
    assert outcomes(run(TWO, rec, TWO_LIST, GOOD.model_copy(update={"window": 44}))) == {"A": "held"}


def test_account_number_files_on_the_first_visit_of_a_series():
    feed = [siu("S12", "701", "501", "11", "202701040900", "P1"), siu("S12", "702", "501", "11", "202701110900", "P1")]
    visits = ["702,501,11,2027-01-11T09:00,A", "701,501,11,2027-01-04T09:00,"]
    rec = ["A,P1,2027-01-11T17:05:00Z,10,11,,"]
    bad = run(feed, rec, visits, GOOD.model_copy(update={"visit_field": "PV1-19"}))
    assert outcomes(bad) == {"A": "wrong_visit"}
    assert bad["notes"][0]["ack"].startswith("AA")
    assert bad["notes"][0]["landed"]["number"] == "701"
    assert outcomes(run(feed, rec, visits)) == {"A": "right"}


def test_supervised_visit_is_found_only_through_the_slot_clinician():
    feed = [siu("S12", "701", "501", "11", "202701110900", "PA9", attending="P1")]
    rec, visits = ["A,PA9,2027-01-11T17:05:00Z,10,11,,"], ["701,501,11,2027-01-11T09:00,A"]
    assert outcomes(run(feed, rec, visits, GOOD.model_copy(update={"clinician_field": "PV1-7"}))) == {"A": "held"}
    assert outcomes(run(feed, rec, visits)) == {"A": "right"}


def test_walk_in_has_no_appointment_number_so_pv1_19_is_the_fallback():
    feed = [adt_a04("509", "33", "202701111110", "P1", "202701111102")]
    rec, visits = ["A,P1,2027-01-11T19:14:00Z,10,33,,"], ["709,509,33,2027-01-11T11:10,A"]
    assert outcomes(run(feed, rec, visits)) == {"A": "right"}
    held = run(feed, rec, visits, GOOD.model_copy(update={"visit_field": "SCH-2"}))
    assert outcomes(held) == {"A": "held"} and "SCH-2" in held["notes"][0]["why"]


def test_cancelled_moved_and_reassigned_visits():
    feed = [*TWO, siu("S15", "701", "501", "11", "202701110900", "P1", sent="202701110700"),
            siu("S13", "702", "502", "22", "202701111500", "P1", sent="202701110701"),
            siu("S14", "702", "502", "22", "202701111500", "P2", sent="202701110702")]
    recs = ["A,P1,2027-01-11T17:05:00Z,10,11,,", "B,P2,2027-01-11T23:05:00Z,10,22,,"]
    assert outcomes(run(feed, recs, TWO_LIST)) == {"A": "held", "B": "right"}


def test_only_messages_that_had_arrived_count():
    feed = [siu("S12", "701", "501", "11", "202701110900", "P1", sent="202701111200")]
    r = run(feed, ["A,P1,2027-01-11T17:00:00Z,10,11,,"], ["701,501,11,2027-01-11T09:00,A"])
    assert outcomes(r) == {"A": "held"}


def test_merged_chart_is_followed_through_a_chain():
    feed = [*TWO, merge("11", "10", "202701110601"), merge("10", "9", "202701110602")]
    assert outcomes(run(feed, ["A,P1,2027-01-11T17:00:00Z,10,9,,"], TWO_LIST)) == {"A": "right"}


def test_a_merge_loop_ends():
    feed = [*TWO, merge("11", "22", "202701110601"), merge("22", "11", "202701110602")]
    assert len(run(feed, ["A,P1,2027-01-11T17:00:00Z,10,11,,"], TWO_LIST)["notes"]) == 1


def test_second_recording_for_a_visit_waits_and_does_not_fall_back_to_time():
    recs = ["A,P1,2027-01-11T17:01:00Z,10,11,,", "B,P1,2027-01-11T17:31:00Z,10,11,,"]  # B: last patient still selected
    r = run(TWO, recs, TWO_LIST)
    assert outcomes(r) == {"A": "right", "B": "held"}
    assert "already has note A" in r["notes"][1]["why"]


def test_wrong_zone_holds_everything_and_the_advice_says_so():
    day = load("\n".join(TWO), HEAD + "A,P1,2027-01-11T17:01:00Z,10,11,,", VHEAD + "\n".join(TWO_LIST))
    utc = GOOD.model_copy(update={"zone": "UTC"})
    assert replay(day, utc)["counts"]["held"] == 1
    best = advise(day, utc)["advice"][0]
    assert (best["setting"], best["value"]) == ("zone", "America/Los_Angeles")


def test_time_with_its_own_offset_ignores_the_zone():
    feed = [siu("S12", "701", "501", "11", "202701110900-0800", "P1", sent="202701110600-0800")]
    r = run(feed, ["A,P1,2027-01-11T17:00:00Z,10,11,,"], ["701,501,11,2027-01-11T09:00,A"], GOOD.model_copy(update={"zone": "UTC"}))
    assert outcomes(r) == {"A": "right"}


def test_ehr_refuses_an_unknown_number():
    feed = [siu("S12", "701", "501", "11", "202701110900", "P1", placer="WEB-1")]
    r = run(feed, ["A,P1,2027-01-11T17:00:00Z,10,11,,"], ["701,501,11,2027-01-11T09:00,A"], GOOD.model_copy(update={"visit_field": "SCH-1"}))
    assert outcomes(r) == {"A": "refused"} and r["notes"][0]["ack"].startswith("AE")


def test_without_the_visit_list_the_answer_is_unknown_not_right():
    r = run(TWO, ["A,P1,2027-01-11T17:01:00Z,10,11,,"], [])
    assert outcomes(r) == {"A": "unchecked"}
    v = verdict(r, 4)
    assert v["go"] is False and "visit list" in v["reasons"][0]


@pytest.mark.parametrize(("counts", "limit", "go"), [
    ({"right": 24, "held": 4}, 4, True), ({"right": 24, "held": 5}, 4, False),
    ({"right": 24, "wrong_visit": 1}, 9, False), ({"right": 24, "refused": 1}, 9, False), ({}, 4, False),
])
def test_go_rule(counts, limit, go):
    zero = dict.fromkeys(["right", "wrong_patient", "wrong_visit", "held", "refused", "unchecked"], 0)
    assert verdict({"counts": zero | counts, "total": sum(counts.values())}, limit)["go"] is go


@pytest.mark.parametrize(("feed", "recs", "visits", "says"), [
    ("hello", "A,P1,2027-01-11T17:01:00Z,10,11,,", "", "MSH"),
    ("", "A,P1,2027-01-11T17:01:00Z,10,11,,", "", "feed is empty"),
    (TWO[0], "", "", "no recordings"),
    (TWO[0], "A,P1,2027-01-11T17:01:00,10,11,,", "", "row 2"),
    (TWO[0], "A,P1,2027-01-11T17:01:00Z,ten,11,,", "", "minutes"),
    (TWO[0], "A,P1,2027-01-11T17:01:00Z,1,11,,\nA,P1,2027-01-11T17:01:00Z,1,11,,", "", "twice"),
    (TWO[0], "A,P1,2027-01-11T17:01:00Z,1,11,,", "701,501,11,2027-01-11T09:00,A\n702,502,11,2027-01-11T09:00,A", "two visits"),
])
def test_bad_input_is_named(feed, recs, visits, says):
    with pytest.raises(BadInput) as e:
        load(feed, HEAD + recs, VHEAD + visits)
    assert says in str(e.value)


def test_unreadable_messages_are_listed_not_hidden():
    broken = "MSH|^~\\&|SCHED|CLINIC|SCRIBE|CLINIC|202701110600||SIU^S12|x|T|2.5.1\nSCH||703|||||||||^^^notatime\nPID|1||5"
    r = run([*TWO, broken], ["A,P1,2027-01-11T17:01:00Z,10,11,,"], TWO_LIST)
    assert outcomes(r) == {"A": "right"}
    assert len(r["problems"]) == 1 and r["problems"][0].startswith("Message 3")


def test_other_separators_and_repeated_ids():
    feed = siu("S12", "701", "501", "11", "202701110900", "P1").replace("11^^^CL^MR", "E77^^^ENT^EPI~11^^^CL^MR")
    feed = feed.replace("^~\\&", "\0").replace("^", "$").replace("\0", "$~\\&").replace("|", "#")
    r = run([feed.replace("\n", "\r")], ["A,P1,2027-01-11T17:01:00Z,10,11,,"], ["701,501,11,2027-01-11T09:00,A"])
    assert outcomes(r) == {"A": "right"}


def test_holding_everything_is_never_advised_as_a_fix():
    # 1 wrong note now. Reading the slots as UTC would leave 0 wrong, because nothing would be filed at all.
    day = load("\n".join(TWO), HEAD + "A,P1,2027-01-11T17:20:00Z,10,,,\nB,P1,2027-01-11T17:31:00Z,10,22,,", VHEAD + "\n".join(TWO_LIST))
    found = advise(day, GOOD.model_copy(update={"no_pick": "nearest"}))["advice"]
    assert [(a["setting"], a["value"]) for a in found] == [("no_pick", "only_one")]


def test_a_crowded_day_stays_small_and_still_counts_every_visit_that_fits():
    # 100 visits in one hour: all 100 fit, 20 are listed. Without the cap a day at the limits ran the server out of memory.
    feed = [siu("S12", str(1000 + i), str(2000 + i), str(3000 + i), f"2027011109{i % 60:02d}", "P1") for i in range(100)]
    note = run(feed, ["A,P1,2027-01-11T17:30:00Z,10,,,"], [], GOOD)["notes"][0]
    assert note["fits"] == 100 and len(note["found"]) == 20
    assert "100 visits fit" in note["why"]


@pytest.mark.parametrize("recs", ["a" * 200_000 + "\n1", HEAD + "A\ud800,P1,2027-01-11T17:01:00Z,10,11,,"])
def test_a_file_that_is_not_text_is_refused_in_words(recs):
    with pytest.raises(BadInput):
        load(TWO[0], recs, "")
    with pytest.raises(BadInput):
        load("\ud800", HEAD, "")


def test_a_repair_id_never_meets_the_id_of_another_recording():
    # A is held and must be filed again. "A-R1" is taken by a recording, and the EHR would answer "already had this message".
    recs = ["A,P1,2027-01-11T17:20:00Z,10,,,", "A-R1,P1,2027-01-11T17:01:00Z,10,11,,"]
    day = load("\n".join(TWO), HEAD + "\n".join(recs), VHEAD + "701,501,11,2027-01-11T09:00,A-R1\n702,502,22,2027-01-11T09:30,A")
    sent = send(day, GOOD, [], [], None)
    assert [m["ack"] for m in sent["messages"]] == ["AA accepted"]
    assert sent["charts"] == {"right": 2, "wrong": 0, "double": 0, "missing": 0}
