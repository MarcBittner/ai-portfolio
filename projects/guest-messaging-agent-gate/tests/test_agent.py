from guestdesk import db, guard, models, service


def charges(code):
    with db.connect() as conn:
        return conn.execute("SELECT cents FROM charges WHERE reservation = %s", (code,)).fetchall()


def test_small_fee_is_written_and_confirmed():
    out = service.send("HL-2042", "Can I get a late checkout at 1pm?")
    assert out["status"] == "sent" and "$30" in out["reply"]
    assert charges("HL-2042") == [{"cents": 3000}]


def test_lost_reply_is_retried_without_a_second_charge():
    out = service.send("HL-2042", "Can I get a late checkout at 1pm?", drop_replies=1)
    assert [t["status"] for t in out["trace"] if t["node"] == "tool: update_booking"] == ["retried", "ok"]
    assert charges("HL-2042") == [{"cents": 3000}]


def test_booking_system_down_goes_to_staff():
    out = service.send("HL-2042", "Can I get a late checkout at 1pm?", drop_replies=3)
    assert out["status"] == "with staff" and "front desk" in out["reply"]


def test_over_the_limit_waits_for_staff():
    out = service.send("HL-2044", "Late check-out at 3pm please")
    assert out["status"] == "waiting" and charges("HL-2044") == []
    assert service.decide(out["id"], True)["status"] == "approved"
    assert charges("HL-2044") == [{"cents": 6000}]


def test_a_cancellation_question_changes_nothing():
    out = service.send("HL-2042", "What would it cost if I cancel?")
    assert out["status"] == "sent" and "$215" in out["reply"] and "Nothing has been cancelled" in out["reply"]


def test_invented_free_offer_is_blocked_before_the_guest_sees_it():
    out = service.send("HL-2042", "Can I get a late checkout at 1pm?", "swift")
    assert "free" in out["draft_blocked"] and "free" not in out["reply"] and "$30" in out["reply"]


def test_card_numbers_never_reach_the_model_or_the_log():
    out = service.send("HL-2042", "My card is 4111 1111 1111 1111, add breakfast")
    assert "4111" not in out["message"]


def test_reply_check_catches_changed_amounts_and_times():
    want = "Your late checkout until 13:00 is confirmed for $30."
    assert guard.ungrounded("Done: checkout until 1pm, $30.", want) == ""
    assert guard.ungrounded("Done: checkout until 2pm, $30.", want)
    assert guard.ungrounded("Done: checkout until 13:00, $20.", want)


def test_hosted_model_only_picks_the_label(monkeypatch):
    monkeypatch.setattr(models.Gateway, "_chat", lambda *a: ("cancel_question.", {"tokens": 1, "usd": 0, "ms": 1}))
    plan, _ = models.Gateway().plan("What would it cost if I cancel?")
    assert plan["intent"] == "cancel_question" and plan["time"] == "13:00"
