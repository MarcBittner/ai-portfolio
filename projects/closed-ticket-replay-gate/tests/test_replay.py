import pytest
from helpers import ANSWERS, SETTINGS, dataset, is_, make_map, one_step, says, ticket

from replaygate.model import MapError
from replaygate.replay import pct, route, run


def paths(result):
    return {p["id"]: p for p in result["paths"]}


def test_first_matching_step_wins_and_exceptions_come_before_their_step():
    step = one_step()
    exc = one_step("Login guide", [is_("sign_in", "institution")], "s1a", exception_of="s1")
    m = make_map(step, exc)
    assert route(m, ticket(1, "x", sign_in="institution")).id == "s1a"
    assert route(m, ticket(2, "x", sign_in="password")).id == "s1"
    assert route(make_map(one_step(when=[is_("type", "a")])), ticket(3, "x", type="b")) is None


def test_an_exception_needs_its_parents_conditions_too():
    step = one_step(when=[is_("type", "login")])
    exc = one_step("Login guide", [is_("sign_in", "institution")], "s1a", exception_of="s1")
    assert route(make_map(step, exc), ticket(1, "x", type="billing", sign_in="institution")) is None


def test_words_match_whole_words_in_any_case():
    m = make_map(one_step(when=[says("new university")]))
    assert route(m, ticket(1, "x", "I joined a NEW  University")) is not None
    assert route(m, ticket(2, "x", "I joined a new university's lab")) is not None
    assert route(make_map(one_step(when=[says("code")])), ticket(3, "x", "the codebook")) is None


def test_only_the_tickets_kept_back_decide():
    # Positions 1-5 repeat: three to look, two to check. All errors sit in "look" positions.
    tickets = [ticket(i, "Login guide" if i % 5 == 0 else "Reset link") for i in range(300)]
    p = paths(run(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS))["s1"]
    assert (p["checked"], p["wrong"]) == (120, 0)
    assert p["mode"] == "alone"


def test_a_good_average_does_not_hide_a_bad_limit():
    # 120 checked, 12 wrong = 10 %: the limit is 5 %, so a person approves.
    tickets = [ticket(i, "Login guide" if i % 25 == 3 else "Reset link")
               for i in range(300)]
    p = paths(run(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS))["s1"]
    assert (p["checked"], p["wrong"]) == (120, 12)
    assert p["mode"] == "approve"
    assert "5%" in p["reason"]


def test_clean_but_too_few_says_how_many_more():
    p = paths(run(dataset([ticket(i, "Reset link") for i in range(50)]), make_map(one_step()), ANSWERS, SETTINGS))["s1"]
    assert (p["checked"], p["wrong"], p["mode"], p["needed"]) == (20, 0, "approve", 39)


def test_account_changes_face_the_stricter_limit():
    tickets = [ticket(i, "Move account") for i in range(300)]
    p = paths(run(dataset(tickets), make_map(one_step("Move account")), ANSWERS, SETTINGS))["s1"]
    assert (p["checked"], p["wrong"], p["mode"], p["needed"]) == (120, 0, "approve", 29)


def test_restricted_answers_stay_with_a_person_however_clean():
    tickets = [ticket(i, "Take offline") for i in range(1000)]
    p = paths(run(dataset(tickets), make_map(one_step("Take offline")), ANSWERS, SETTINGS))["s1"]
    assert p["mode"] == "person"


def test_a_draft_that_is_usually_wrong_wastes_the_reviewer():
    # Right 1 in 8 of those checked, 10 minutes by hand: 1.25 minutes won, 2 minutes spent reading.
    tickets = [ticket(i, "Reset link" if i % 20 == 3 else "Login guide") for i in range(300)]
    p = paths(run(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS))["s1"]
    assert p["mode"] == "person"
    assert "reading" in p["reason"]


def test_sending_alone_must_also_beat_review_on_time():
    # 1 wrong of 120 passes a 5 % limit. By hand 10 min. Alone: 119/120*10 - 1/120*rework.
    # Review: 119/120*10 - 2. Rework above 240 minutes makes review the cheaper way.
    tickets = [ticket(i, "Login guide" if i == 3 else "Reset link") for i in range(300)]
    m = make_map(one_step())
    assert paths(run(dataset(tickets), m, ANSWERS, SETTINGS))["s1"]["mode"] == "alone"
    dear = SETTINGS.model_copy(update={"rework_minutes": 300})
    p = paths(run(dataset(tickets), m, ANSWERS, dear))["s1"]
    assert p["mode"] == "approve" and "costs more" in p["reason"]


def test_totals_by_hand():
    # 300 tickets over 30 days, 10 min each. Checked 120, wrong 6 = 5 % -> review. 300 a month * 5 % = 15 wrong.
    tickets = [ticket(i, "Login guide" if i % 50 == 3 else "Reset link", day=i // 10) for i in range(300)]
    r = run(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS)
    p = paths(r)["s1"]
    assert (p["checked"], p["wrong"], p["a_month"]) == (120, 6, 300)
    assert r["totals"]["wrong_if_all_sent"] == pytest.approx(15)
    assert r["totals"]["wrong_with_gate"] == 0
    # Saved with review: 0.95*10 - 2 = 7.5 min * 300 = 37.5 h
    assert r["totals"]["hours_saved"] == pytest.approx(37.5)


def test_handing_to_a_person_is_neither_right_nor_wrong():
    tickets = [ticket(i, "Reset link", day=i) for i in range(50)]
    r = run(dataset(tickets), make_map(one_step("Hand to a person")), ANSWERS, SETTINGS)
    assert r["totals"]["checked"] == 0 and r["totals"]["wrong_if_all_sent"] == 0
    assert paths(r)["s1"]["mode"] == "person"


@pytest.mark.parametrize("bad", [
    make_map(),
    make_map(one_step("No such answer")),
    make_map(one_step(when=[is_("no_such_field", "x")])),
    make_map(one_step(), one_step()),
    make_map(one_step(exception_of="gone")),
])
def test_a_broken_map_is_refused_in_words(bad):
    with pytest.raises(MapError):
        run(dataset([ticket(1, "Reset link")]), bad, ANSWERS, SETTINGS)


def test_a_field_filled_in_after_the_reply_cannot_steer_the_map():
    d = dataset([ticket(1, "Reset link", closing_tag="login")])
    d.after_reply, d.fields = ["closing_tag"], []
    with pytest.raises(MapError, match="after the reply"):
        run(d, make_map(one_step(when=[is_("closing_tag", "login")])), ANSWERS, SETTINGS)


def test_old_good_tickets_do_not_outvote_a_bad_fortnight():
    # 1000 clean tickets over 100 days, then 50 in the last 10 days with every second one wrong.
    # Kept back: 400 clean + 20 recent with 10 wrong = 2.4 %, at worst 4.1 %: inside 5 % on the whole count.
    old = [ticket(i, "Reset link", day=i // 10) for i in range(1000)]
    new = [ticket(1000 + i, "Login guide" if i % 10 in (3, 9) or i % 10 == 1 else "Reset link", day=110 + i // 5)
           for i in range(50)]
    p = paths(run(dataset(old + new), make_map(one_step()), ANSWERS, SETTINGS))["s1"]
    assert (p["checked"], p["wrong"]) == (420, 10) and p["worst"] < 0.05
    assert p["recent"] == {"checked": 20, "wrong": 10}
    assert p["mode"] == "approve" and "last 14 days" in p["reason"]


def test_one_slip_in_the_last_fortnight_changes_nothing():
    tickets = [ticket(i, "Login guide" if i == 993 else "Reset link", day=i // 10) for i in range(1000)]
    assert paths(run(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS))["s1"]["mode"] == "alone"


def test_the_sentence_and_the_bar_round_the_same_way():
    assert [pct(x) for x in (0.225, 0.125, 0.0125, 0.05, 0)] == ["23%", "13%", "1.3%", "5%", "0%"]
