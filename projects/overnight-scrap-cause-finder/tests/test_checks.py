from scrapcause.checks import check_answer
from scrapcause.gather import gather


def ids(g, record, word=""):
    return [x["id"] for x in g.sent if x["record"] == record and word in x["text"]]


def answer(*sentences, cause="setting_left_over"):
    return {"sentences": [{"text": t, "cites": c} for t, c in sentences], "cause": cause, "change": "puller_speed"}


def good(g):
    change = ids(g, "order", "changeover")
    line2 = ids(g, "log", " L2 ")
    return (
        "The tube changed at 22:40 to a wall of 0.25 mm.", change,
    ), (
        "Scrap rose because the puller stayed at 16.9 m/min; Line 2 ran the same lot.", change + line2[:1] + ids(g, "calc"),
    )


def test_a_true_answer_passes(service):
    g = gather(service.db, "C01", None)
    got = check_answer(answer(*good(g)), g)
    assert [s["ok"] for s in got["sentences"]] == [True, True] and got["cause"] == "setting_left_over"


def test_a_number_that_is_not_in_the_cited_line_is_struck(service):
    g = gather(service.db, "C01", None)
    change = ids(g, "order", "changeover")
    for text in ("The puller should run at 19.5 m/min.", "The change was at 21:40.", "The wall is 0.25 bar."):
        got = check_answer(answer((text, change)), g)
        assert not got["sentences"][0]["ok"], text


def test_a_source_that_was_not_read_is_struck(service):
    g = gather(service.db, "C01", None)
    got = check_answer(answer(("The tube changed.", ["order:99"])), g)
    assert not got["sentences"][0]["ok"]


def test_because_needs_a_line_from_before_and_a_line_that_rules_out_the_other_suspect(service):
    g = gather(service.db, "C01", None)
    change = ids(g, "order", "changeover")
    got = check_answer(answer(("Scrap rose because the puller was not changed.", change)), g)
    assert not got["sentences"][0]["ok"] and got["cause"] == "not_settled"


def test_when_the_cause_falls_the_answer_says_what_is_missing(service):
    g = gather(service.db, "C01", None)
    got = check_answer(answer(*good(g), cause="bad_resin_lot"), g)
    assert got["cause"] == "not_settled" and got["missing"]


def test_a_wall_the_speed_does_not_explain_is_not_accepted(service):
    g = gather(service.db, "U04", None)
    got = check_answer(answer(*good(g)), g)
    assert got["cause"] == "not_settled"
