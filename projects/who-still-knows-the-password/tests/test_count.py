"""The count on the page is the count of this run."""
from whoknows import count


def test_ninety_events_fourteen_logins_and_another_seed_than_the_rules_were_written_on():
    result = count.run()
    assert result["events"] == 90 and result["logins"] == 14
    assert count.SHOWN_SEED != count.RULE_SEED


def test_both_checks_are_scored_on_the_same_cases():
    r = count.run()
    known = r["still_known"]
    for name in ("usual", "history"):
        s = r[name]
        assert s["found"] + s["missed"] + s["cannot_known"] == known
    assert r["usual"]["cannot"] == 0


def test_history_finds_more_and_does_not_call_everything_open():
    r = count.run()
    assert r["history"]["found"] > r["usual"]["found"]
    assert r["history"]["false_open"] < r["pairs"] / 5


def test_the_checker_is_never_given_the_record():
    world = count.make_world(count.SHOWN_SEED)
    assert "truth" not in vars(world.files)


def test_the_page_line_is_built_from_the_run():
    r = count.run()
    u, h = r["usual"], r["history"]
    assert r["line"] == (f"In 90 departures and moves: the list of today finds {u['found']} of {r['still_known']} "
                         f"passwords still known. With the history: {h['found']}. Not decidable: {h['cannot']}.")
