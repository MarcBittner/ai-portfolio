import logs
import pytest

from listingtracer.log import parse_log
from listingtracer.trace import trace


def one(text, target=300):
    lines, problems = parse_log(logs.log(text))
    assert not problems
    return trace(lines, target)["homes"][0]


def shown(home):
    return {s["id"]: (s["ver"], s["state"]) for s in home["surfaces"]}


def cause(home):
    return [(f["hop"], f["cause"]) for f in home["faults"]]


def steps(home):
    return [s["type"] for s in home["plan"]]


def test_older_update_that_lands_last_is_blamed_on_the_store_and_repaired_from_the_top():
    h = one(logs.LATE_AT_STORE)
    assert shown(h) == {"dashboard": (6, "wrong"), "search": (6, "wrong"), "page": (6, "wrong")}
    assert cause(h) == [("store", "late_overwrite")]
    assert steps(h) == ["refetch", "reindex", "evict"]
    assert h["faults"][0]["evidence"] == [5, 9]
    # 08:14:06 to 08:50:00
    assert h["wrong_s"] == 35 * 60 + 54


def test_index_overwritten_while_the_store_is_right():
    h = one(logs.LATE_AT_INDEX)
    assert shown(h) == {"dashboard": (7, "right"), "search": (6, "wrong"), "page": (7, "right")}
    assert cause(h) == [("index", "late_overwrite")]
    assert steps(h) == ["reindex"]


def test_failed_index_write_nobody_retried():
    h = one(logs.INDEX_FAILED)
    assert cause(h) == [("index", "failed_write")] and steps(h) == ["reindex"]


def test_page_saved_after_the_evict_is_told_apart_from_an_evict_that_failed():
    raced, failed = one(logs.STALE_FILL), one(logs.EVICT_FAILED)
    assert cause(raced) == [("page", "stale_fill")] and cause(failed) == [("page", "failed_evict")]
    assert steps(raced) == steps(failed) == ["evict"]


def test_page_copy_that_expired_counts_as_right():
    # Filled 08:10:02.3 for 1800 s, so at 08:45 the page reads the store again.
    h = one(logs.STALE_FILL + "08:45:00 index.write v6 msg=m1")
    assert shown(h)["page"] == (6, "right") and h["verdict"] == "right"


def test_every_screen_agrees_and_every_screen_is_wrong():
    h = one(logs.NEVER_RECEIVED)
    assert {v for v, _ in shown(h).values()} == {5}
    assert cause(h) == [("feed", "never_received")] and steps(h) == ["refetch", "reindex", "evict"]


def test_an_update_still_on_its_way_is_not_an_incident():
    text = logs.START + "08:10:00 feed.published v6 status=pending price=1\n08:12:00 index.write v5 msg=x"
    assert one(text, target=300)["verdict"] == "in_time"
    assert one(text, target=60)["verdict"] == "wrong"


def test_two_contents_for_one_version_is_handed_back_to_the_feed():
    h = one(logs.SAME_VERSION_TWICE)
    assert h["verdict"] == "conflict" and h["plan"] == []


def test_harm_names_the_buyer_who_asks_to_tour_a_home_that_is_gone():
    assert "pending" in one(logs.LATE_AT_STORE)["harm"]


@pytest.mark.parametrize("row, reason", [
    ("not json", "not JSON"),
    ('{"ts":"yesterday","svc":"store","op":"write","home":"H1","ver":1,"msg":"a"}', "ts"),
    ('{"ts":"2026-03-12T08:00:00Z","svc":"store","op":"write","home":"H1","ver":-1,"msg":"a"}', "ver"),
    ('{"ts":"2026-03-12T08:00:00Z","svc":"feed","op":"published","home":"H1","ver":1,"status":"gone","price":1}',
     "status"),
    ('{"ts":"2026-03-12T08:00:00Z","svc":"feed","op":"published","home":"H1","ver":1,"status":"sold","price":NaN}',
     "price"),
    ('{"ts":"2026-03-12T08:00:00Z","svc":"mail","op":"sent","home":"H1"}', "mail.sent"),
    ('[1]', "object"),
])
def test_bad_lines_are_named_and_the_rest_is_still_read(row, reason):
    lines, problems = parse_log(logs.log(logs.INDEX_FAILED) + "\n" + row)
    assert len(lines) == 7 and problems[0]["line"] == 8 and reason in problems[0]["reason"]


def test_lines_may_arrive_out_of_order():
    text = "\n".join(reversed(logs.log(logs.LATE_AT_STORE).splitlines()))
    lines, _ = parse_log(text)
    assert cause(trace(lines, 300)["homes"][0]) == [("store", "late_overwrite")]
