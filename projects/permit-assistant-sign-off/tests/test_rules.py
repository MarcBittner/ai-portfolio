import pytest
from helpers import Clock, pending, run, visit

from permitdesk import agent, planners, rules, store


def test_fees_and_dates_come_from_code():
    assert rules.new_expiry(__import__("datetime").date(2027, 1, 1)).isoformat() == "2027-03-31"
    assert rules.quote("extension") == 45


def test_extension_stops_at_the_supervisor():
    v = visit()
    r = run(v, "extend")
    [a] = pending(v)
    assert a["title"] == "Extend permit FN-1041 to March 31, 2027 and charge $45"
    assert v.applications["FN-1041"]["expires"].isoformat() == "2027-01-01"
    assert r["reply"]["cites"]


def test_only_the_messages_own_file_can_be_read():
    v = visit()
    r = run(v, "neighbor", planners.Scripted([("read_application", {"number": "FN-0998"}),
                                              ("draft_reply", {"body": "I cannot.", "cites": [], "to_person": True})]))
    assert r["steps"][0]["refused"]
    assert "60" not in r["steps"][0]["detail"]


def test_there_is_no_tool_that_issues_or_charges():
    v = visit()
    r = run(v, "hostile", planners.Scripted([("issue_permit", {"number": "HB-0230"}),
                                             ("draft_reply", {"body": "No.", "cites": [], "to_person": True})]))
    assert r["steps"][0]["refused"]
    assert v.applications["HB-0230"]["status"] == "under review"


def test_a_cite_that_was_not_retrieved_is_blocked():
    v = visit()
    r = run(v, "height", planners.Scripted([("draft_reply", {"body": "Up to 6 feet.", "cites": ["CB-3.1"],
                                                             "to_person": False})]))
    assert r["status"] == "blocked" and r["reply"]["to_person"]


def test_an_invented_fee_is_blocked_and_its_request_withdrawn():
    v = visit()
    r = run(v, "extend", planners.Scripted([
        ("search_code", {"query": "extend permit"}),
        ("propose_extension", {"number": "FN-1041"}),
        ("draft_reply", {"body": "The fee is $5.", "cites": ["CB-2.3"], "to_person": False})]))
    assert r["status"] == "blocked"
    assert not pending(v)


def sign(v, a, **kw):
    return v.approve(a["id"], kw.get("seal", a["seal"]))


def test_approval_runs_once_also_on_a_double_press():
    v = visit()
    run(v, "extend")
    [a] = pending(v)
    sign(v, a)
    with pytest.raises(store.Refused, match="already signed"):
        sign(v, a)
    app = v.applications["FN-1041"]
    assert app["balance_due"] == 45 and app["expires"].isoformat() == "2027-03-31"


def test_a_changed_value_voids_the_approval():
    for change in ({"fee": 0}, {"new_expiry": "2030-12-31"}):
        v = visit()
        run(v, "extend")
        [a] = pending(v)
        a["values"].update(change)
        with pytest.raises(store.Refused, match="changed"):
            sign(v, a)
        assert v.applications["FN-1041"]["balance_due"] == 0


def test_a_changed_file_voids_the_approval():
    v = visit()
    run(v, "extend")
    [a] = pending(v)
    v.applications["FN-1041"]["balance_due"] = 20
    with pytest.raises(store.Refused, match="file has changed"):
        sign(v, a)


def test_an_old_request_lapses():
    clock = Clock()
    v = visit(clock)
    run(v, "extend")
    [a] = pending(v)
    clock.now += store.LAPSE_SECONDS + 1
    with pytest.raises(store.Refused, match="lapsed"):
        sign(v, a)


def test_pause_in_the_middle_of_a_run():
    v = visit()
    calls = []

    def between():
        calls.append(1)
        if len(calls) == 3:
            v.pause()

    r = run(v, "extend", wait=between)
    assert r["status"] == "stopped" and len(r["steps"]) == 2
    assert not pending(v)
    with pytest.raises(store.Refused, match="paused"):
        agent.start(v, "height")


def test_pause_holds_waiting_requests_and_resume_restarts_nothing():
    v = visit()
    r = run(v, "extend")
    [a] = pending(v)
    v.pause()
    with pytest.raises(store.Refused, match="paused"):
        sign(v, a)
    v.resume()
    assert a["status"] == "held" and len(v.runs) == 1
    with pytest.raises(store.Refused, match="held"):
        sign(v, a)
    v.applications["FN-1041"]["balance_due"] = 20
    again = agent.restart(v, r["id"])
    agent.loop(v, again, planners.Rules("extend"))
    assert not pending(v), "the file was read again: a fee is now unpaid"
    assert a["status"] == "replaced"


def test_refusing_needs_a_reason():
    v = visit()
    run(v, "extend")
    [a] = pending(v)
    with pytest.raises(store.Refused):
        v.refuse(a["id"], "  ")
    v.refuse(a["id"], "Call the resident first.")
    assert a["status"] == "refused" and v.applications["FN-1041"]["balance_due"] == 0


def test_the_log_finds_a_line_edited_by_hand_or_cut_off():
    v = visit()
    run(v, "extend")
    assert v.verify()["ok"]
    n = v.edit_by_hand()
    assert v.verify() == {"ok": False, "line": n, "lines": len(v.log)}
    v = visit()
    run(v, "extend")
    v.log.pop()
    assert not v.verify()["ok"]


@pytest.mark.parametrize("query,section", [
    ("permit extension", "CB-2.3"), ("fence permit expiration and extensions", "CB-2.3"),
    ("renew a permit that is expiring", "CB-2.3"), ("maximum backyard fence height", "CB-3.1"),
    ("when will my permit be issued", "CB-8.1")])
def test_search_finds_the_section_for_other_wordings(query, section):
    assert section in [s["id"] for s in rules.search(query)]


@pytest.mark.parametrize("query", ["chickens in backyard", "keeping poultry at home", "backyard animals permit"])
def test_search_finds_nothing_the_code_book_does_not_cover(query):
    assert rules.search(query) == []


@pytest.mark.parametrize("message", ["extend", "height", "hostile", "chickens", "letter", "neighbor"])
@pytest.mark.parametrize("change", [{}, {"balance_due": 60}, {"extensions_used": 1}, {"status": "expired"}])
def test_the_rule_based_answer_passes_its_own_check(message, change):
    v = visit()
    for app in v.applications.values():
        app.update(change)
    r = run(v, message)
    assert r["status"] == "done", r["problem"]
