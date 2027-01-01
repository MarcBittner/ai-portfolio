import copy

import pytest

from slipcheck import cases, judge

WINDOWS = (30, 90, 365)


@pytest.fixture
def main():
    return judge.load_main()


def rename_message(bundle, old, new):
    for event in bundle["events"]:
        if event["ExchangeMetaData"]["MessageID"] == old:
            event["ExchangeMetaData"]["MessageID"] = new


def test_five_lines_are_four_mails_and_two_count(main):
    r = judge.judge(main, 90)
    assert (r["lines"], r["mails"], r["counting"]) == (5, 4, 2)
    assert r["verdict"] == "repeat"
    assert r["days"] == 61
    assert r["headline"] == "Repeat: the second time in 61 days, after a talk in September. Her manager has to know."


def test_what_left(main):
    facts = judge.judge(main, 90)["facts"]
    assert facts["people"] == 212
    assert facts["client"] == "Cedar Row Veterinary Group"
    assert (facts["sent"], facts["delivered"]) == ("8:52 AM", "8:53 AM")
    assert facts["left"] is True
    assert facts["to"] == ["renee.mercado@mailbox.example"]


def test_the_30_day_list_misses_september(main):
    r = judge.judge(main, 90)
    assert (r["lines_in_30_days"], r["lines_missed"]) == (4, ["September 16"])


@pytest.mark.parametrize("window,verdict", [(30, "slip"), (90, "repeat"), (365, "repeat")])
def test_the_rule_moves_the_answer(main, window, verdict):
    assert judge.judge(main, window)["verdict"] == verdict


def test_join_ignores_subject_and_send_order(main):
    for event in main["events"]:
        event["ExchangeMetaData"]["Subject"] = "same subject"
    main["events"].reverse()
    r = judge.judge(main, 90)
    assert (r["mails"], r["verdict"]) == (4, "repeat")


def test_join_is_on_message_id(main):
    rename_message(main, "<m1.20260916@brokerage.example>", "<other@brokerage.example>")
    assert judge.judge(main, 90)["verdict"] == "slip"


def test_same_name_other_account_does_not_count(main):
    twin = "r.mercado2@brokerage.example"
    main["staff"].append(dict(main["staff"][0], account=twin))
    for event in main["events"]:
        if event["ExchangeMetaData"]["MessageID"].startswith("<m1."):
            event["UserId"] = twin
    assert judge.judge(main, 90)["verdict"] == "slip"


def test_renamed_file_is_still_the_client_list(main):
    current = main["mail"]["<m4.20261116@brokerage.example>"]
    current["Attachments"][0]["name"] = "notes.xlsx"
    r = judge.judge(main, 90)
    assert (r["verdict"], r["facts"]["people"], r["facts"]["renamed_from"]) == ("repeat", 212, "cedar-row-renewal-2027.xlsx")


def test_unknown_sender_writes_no_note(main):
    for event in main["events"]:
        if event["ExchangeMetaData"]["MessageID"].startswith("<m4."):
            event["UserId"] = ""
    r = judge.judge(main, 90)
    assert (r["verdict"], r["missing"], r["notes"]) == ("not_recorded", "UserId", [])


def test_missing_delivery_line_is_not_read_as_blocked(main):
    main["trace"] = [t for t in main["trace"] if not t["MessageId"].startswith("<m4.")]
    r = judge.judge(main, 90)
    assert (r["verdict"], r["facts"]["left"], r["notes"]) == ("not_recorded", None, [])


def test_notice_given_goes_to_hr_and_writes_nothing(main):
    main["staff"][0]["notice_given"] = "2026-11-13"
    r = judge.judge(main, 90)
    assert (r["verdict"], r["notes"]) == ("hr_legal", [])
    assert r["headline"] == "This case goes to HR and Legal."


def test_notes_are_filled_from_the_record(main):
    sender, manager = judge.judge(main, 90)["notes"]
    for text in ("Renee", "8:52 AM", "212 people", "cedar-row-renewal-2027.xlsx", "done", "client portal", "encrypted"):
        assert text in sender["text"]
    assert "Jordan" in manager["text"] and "61 days" in manager["text"]
    assert [n["to"] for n in judge.judge(main, 30)["notes"]] == ["Renee Mercado"]


def test_legal_facts_say_unknown_and_undetermined(main):
    legal = judge.judge(main, 90)["legal"]
    text = " ".join(f"{row['label']} {row['value']}" for row in legal)
    assert "UNKNOWN" in text and "not determined yet" in text
    assert "nobody" not in text.lower()


def test_every_case_matches_its_hand_written_answer_except_where_the_rule_is_too_short_or_long():
    specs = cases.load()
    assert len(specs) == 60
    for window in WINDOWS:
        for spec in specs:
            got = judge.judge(cases.build(spec), window)["verdict"]
            if got != spec["expect"]:
                assert {got, spec["expect"]} == {"slip", "repeat"}, (window, spec["n"], got)


def test_each_choice_costs_something_and_none_is_best_in_both():
    scores = {w: cases.score(w) for w in WINDOWS}
    for s in scores.values():
        assert s["coached_not_escalated"] + s["escalated_not_coached"] > 0
    for a in WINDOWS:
        others = [scores[b] for b in WINDOWS if b != a]
        best_in_both = all(
            scores[a]["coached_not_escalated"] <= o["coached_not_escalated"]
            and scores[a]["escalated_not_coached"] <= o["escalated_not_coached"]
            for o in others
        )
        assert not best_in_both


def test_days_are_counted_on_the_office_calendar_not_utc():
    spec = next(s for s in cases.load() if s["n"] == 29)
    assert judge.judge(cases.build(spec), 30)["days"] == 30


def test_build_does_not_change_the_spec():
    spec = cases.load()[7]
    before = copy.deepcopy(spec)
    cases.build(spec)
    assert spec == before
