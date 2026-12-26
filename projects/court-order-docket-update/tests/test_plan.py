from datetime import date

from docketupdate.plan import make_plan
from docketupdate.sample import DOCKET, ORDERS, TODAY, WRONG_READING

FIRST = ORDERS[0]["text"]


def plan(text, model_ops=None, decisions=None, docket=None, today=TODAY):
    return make_plan(docket or DOCKET, text, today, model_ops=model_ops, decisions=decisions or {})


def rows(p):
    return {r["id"]: r for r in p["rows"]}


def dates(p):
    return {r["id"]: r["after"] for r in p["rows"]}


def decide(p, starts):
    return {h["id"]: next(o["value"] for o in h["options"] if o["label"].startswith(starts)) for h in p["holds"]}


def test_the_sample_docket_agrees_with_its_own_rules():
    p = plan("Nothing changes.")
    assert all(r["status"] in ("stays", "done") for r in p["rows"])
    assert {k: v for k, v in dates(p).items() if k in ("rebuttal", "answers", "written", "disclosures", "objections", "offer")} == {
        "rebuttal": "2027-02-18", "answers": "2027-01-22", "written": "2027-02-10", "disclosures": "2027-04-16",
        "objections": "2027-04-30", "offer": "2027-05-03"}


def test_trial_moves_expert_deadline_does_not():
    p = plan(FIRST)
    r = rows(p)
    assert r["trial"]["after"] == "2027-09-20"
    assert r["disclosures"]["after"] == "2027-08-20"
    assert r["objections"]["after"] == "2027-09-03"
    assert r["offer"]["after"] == "2027-09-03"
    assert r["expert"]["status"] == "stays" and r["expert"]["after"] == "2027-01-19"
    assert r["rebuttal"]["after"] == "2027-02-18"
    assert r["answers"]["status"] == "stays" and r["driver"]["status"] == "stays"
    assert any("8 days" in w for w in r["expert"]["warnings"])


def test_weekday_that_does_not_fit_the_date_stops_the_plan():
    p = plan(FIRST)
    assert [h["kind"] for h in p["holds"]] == ["weekday"]
    r = rows(p)
    assert r["close"]["status"] == "waits" and r["written"]["status"] == "waits"
    assert p["ready"] is False
    hold = p["holds"][0]
    assert hold["suggested"] == "2027-06-11"

    fri = plan(FIRST, decisions=decide(p, "Fri, Jun 11"))
    assert fri["ready"] and dates(fri)["close"] == "2027-06-11" and dates(fri)["written"] == "2027-05-12"
    sat = plan(FIRST, decisions=decide(p, "Sat, Jun 12"))
    assert dates(sat)["written"] == "2027-05-13"
    assert any("does not roll" in w for w in rows(sat)["close"]["warnings"])
    keep = plan(FIRST, decisions=decide(p, "Keep"))
    assert keep["ready"] and dates(keep)["close"] == "2027-03-12"


def test_order_that_leaves_dates_out_of_sequence_is_flagged():
    p = plan(FIRST)
    p = plan(FIRST, decisions=decide(p, "Fri"))
    assert any("before discovery closes" in w for w in rows(p)["dispositive"]["warnings"])


def test_extension_of_everything_moves_only_what_the_court_set():
    text = "All remaining deadlines, including the trial date, are extended by 60 days."
    p = plan(text)
    got = dates(p)
    # Jan 19 + 60 = Sat Mar 20, so Mon Mar 22. May 17 + 60 = Fri Jul 16.
    assert got["expert"] == "2027-03-22" and got["trial"] == "2027-07-16" and got["dispositive"] == "2027-06-01"
    assert got["answers"] == "2027-01-22" and got["driver"] == "2027-02-04" and got["initial"] == "2026-10-16"
    # Counted again from the moved expert date, not shifted: Mar 22 + 30 = Wed Apr 21.
    assert got["rebuttal"] == "2027-04-21"


def test_all_deadlines_without_a_word_on_trial_asks():
    p = plan("All deadlines are extended by 60 days.")
    assert [h["kind"] for h in p["holds"]] == ["trial_scope"]
    assert rows(p)["trial"]["status"] == "waits"
    p2 = plan("All deadlines are extended by 60 days.", decisions={p["holds"][0]["id"]: "stay"})
    assert dates(p2)["trial"] == "2027-05-17" and dates(p2)["expert"] == "2027-03-22"


def test_stay_takes_off_court_dates_and_adds_the_report():
    p = plan(ORDERS[2]["text"])
    r = rows(p)
    assert r["trial"]["status"] == "off" and r["trial"]["after"] is None
    assert r["disclosures"]["status"] == "off"
    assert r["answers"]["status"] == "stays" and r["answers"]["warnings"]
    assert [(x["name"], x["after"]) for x in p["rows"] if x["status"] == "new"] == [("Joint status report", "2027-03-26")]


def test_done_and_unread_and_conflicts_are_held():
    assert [h["kind"] for h in plan("Initial disclosures are due February 1, 2027.")["holds"]] == ["done"]
    assert [h["kind"] for h in plan("The parties shall confer by April 9, 2027.")["holds"]] == ["unread"]
    assert [h["kind"] for h in plan("Trial is reset to June 7, 2027. Trial is reset to June 14, 2027.")["holds"]] == ["two_dates"]
    p = plan("The dispositive motion deadline of April 9, 2027 remains in effect.")
    assert [h["kind"] for h in p["holds"]] == ["calendar_differs"]


def test_unread_date_can_be_tied_to_a_deadline():
    p = plan("The parties shall confer by April 9, 2027.")
    h = p["holds"][0]
    p = plan("The parties shall confer by April 9, 2027.", decisions={h["id"]: "entry:driver"})
    assert dates(p)["driver"] == "2027-04-09" and p["ready"]


def test_two_deadlines_with_the_same_meaning_ask_which():
    docket = [*DOCKET, {**next(e for e in DOCKET if e["id"] == "expert"), "id": "x2", "name": "Defendant's expert disclosures"}]
    p = plan("Expert disclosures are due March 1, 2027.", docket=docket)
    assert [h["kind"] for h in p["holds"]] == ["which"]
    p = plan("Defendant's expert disclosures are due March 1, 2027.", docket=docket)
    assert p["holds"] == [] and dates(p)["x2"] == "2027-03-01" and dates(p)["expert"] == "2027-01-19"


def test_wrong_reading_is_refused_and_does_not_reach_the_plan():
    p = plan(FIRST, model_ops=WRONG_READING)
    reasons = " ".join(x["reason"] for x in p["refused"])
    assert len(p["refused"]) == 3
    assert "does not name" in reasons and "is not in the quote" in reasons and "not in the order" in reasons
    assert dates(p)["expert"] == "2027-01-19"
    assert dates(p)["trial"] == "2027-09-20"
    # The rules read the discovery date, and its weekday is wrong anyway: one question, not two.
    assert [h["kind"] for h in p["holds"]] == ["weekday"]


def test_a_change_the_model_missed_is_asked_about():
    p = plan("Trial is continued to September 20, 2027.", model_ops=[])
    assert [h["kind"] for h in p["holds"]] == ["missed"] and rows(p)["trial"]["status"] == "waits"
    h = p["holds"][0]["id"]
    assert dates(plan("Trial is continued to September 20, 2027.", model_ops=[], decisions={h: "rules"}))["trial"] == "2027-09-20"
    assert dates(plan("Trial is continued to September 20, 2027.", model_ops=[], decisions={h: "none"}))["trial"] == "2027-05-17"


def test_a_right_model_reading_gives_the_same_plan_as_the_rules():
    good = [
        {"action": "set", "key": "trial", "date": "2027-09-20", "quote": "is continued to September 20, 2027"},
        {"action": "set", "key": "final_pretrial", "date": "2027-09-08", "quote": "The final pretrial conference is reset to September 8, 2027"},
        {"action": "set", "key": "discovery_close", "date": "2027-06-12", "quote": "The close of discovery is extended to Friday, June 12, 2027"},
        {"action": "keep_all", "key": "", "quote": "All other deadlines in the Scheduling Order"},
    ]
    p = plan(FIRST, model_ops=good)
    assert p["refused"] == [] and [h["kind"] for h in p["holds"]] == ["weekday"]
    assert dates(p) == dates(plan(FIRST))


def test_model_cannot_use_the_old_date_or_a_denied_request():
    p = plan(FIRST, model_ops=[{"action": "set", "key": "trial", "date": "2027-05-17", "quote": "currently set for May 17, 2027"}])
    assert "old date" in p["refused"][0]["reason"]
    text = "The request to extend expert disclosures to April 19, 2027 is DENIED."
    p = plan(text, model_ops=[{"action": "set", "key": "expert", "date": "2027-04-19", "quote": "extend expert disclosures to April 19, 2027"}])
    assert "denied" in p["refused"][0]["reason"] and dates(p)["expert"] == "2027-01-19"


def test_garbage_from_the_model_is_refused_not_a_crash():
    junk = [{"action": "explode"}, {"action": "set", "key": "trial", "date": "soon", "quote": "x"}, "hello", {}, None,
            {"action": "shift_all", "days": -4, "quote": "All other deadlines"}]
    p = plan(FIRST, model_ops=junk)
    assert len(p["refused"]) == 6 and dates(p)["expert"] == "2027-01-19"


def test_date_already_past_is_said():
    p = plan("Trial is reset to January 25, 2027.", today=date(2027, 1, 11))
    assert any("already passed" in w for w in rows(p)["disclosures"]["warnings"])


def test_empty_docket_gets_new_entries():
    p = make_plan([], "Trial is set for September 20, 2027.", TODAY)
    assert [(r["status"], r["after"]) for r in p["rows"]] == [("new", "2027-09-20")]


def test_second_order_after_a_stay_does_not_count_old_removals_as_changes():
    from docketupdate.plan import apply_plan
    off = apply_plan(DOCKET, plan(ORDERS[2]["text"]), "Order")
    p = plan("Trial is set for September 20, 2027.", docket=off)
    r = rows(p)
    assert r["trial"]["status"] == "moves" and r["disclosures"]["after"] == "2027-08-20"
    assert r["expert"]["status"] == "stays" and r["expert"]["after"] is None
    assert p["changes"] == 4


def test_approved_docket_plans_to_no_change_the_second_time():
    from docketupdate.plan import apply_plan
    p = plan(FIRST)
    p = plan(FIRST, decisions=decide(p, "Fri"))
    again = plan(FIRST, docket=apply_plan(DOCKET, p, "Order"), decisions=decide(p, "Fri"))
    assert again["changes"] == 0 and not again["ready"]


def test_same_unread_date_asks_once():
    assert len(plan("June 1, 2027 " * 40)["holds"]) == 1
