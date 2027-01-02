from draftmorning import morning


def test_same_messages_same_minutes_in_both_runs():
    assert morning.without_drafts() == morning.without_drafts()


def test_second_readers_minutes_count():
    none, every = morning.with_drafts("sample"), morning.with_drafts("all")
    assert every["minutes"] - none["minutes"] > 2


def test_wrong_client_draft_is_stopped_when_marked_and_sent_when_sampled():
    assert morning.with_drafts("marked")["stopped"] == ["m057"]
    assert morning.with_drafts("marked")["wrong_refunds_sent"] == 0
    assert morning.with_drafts("sample")["wrong_refunds_sent"] == 1


def test_reader_who_misses_lets_some_through():
    sent = sum(morning.with_drafts("marked", s, catch=0.8)["wrong_refunds_sent"] for s in range(1, 101))
    assert 5 <= sent <= 40


def test_gain_ends_where_both_take_the_same_minutes():
    share = morning.gain_ends_at("marked", mornings=10)
    hand = sum(morning.without_drafts(s)["minutes"] for s in range(1, 11))
    assert sum(morning.with_drafts("marked", s, anew=share)["minutes"] for s in range(1, 11)) >= hand
    assert sum(morning.with_drafts("marked", s, anew=share - 1)["minutes"] for s in range(1, 11)) < hand
