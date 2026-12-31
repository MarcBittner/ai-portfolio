from agenthandover.history import History


def filled():
    history = History()
    for text in ("Agent registered.", "Owner left.", "Agent paused."):
        history.add(text)
    return history


def test_untouched_history_checks_out():
    history = filled()
    assert history.check(history.lines, last_seen=history.head) == {"ok": True, "lines": 3}


def test_a_changed_line_is_found():
    history = filled()
    lines = [dict(line) for line in history.lines]
    lines[1]["text"] = "Owner stayed."
    assert history.check(lines) == {"ok": False, "lines": 3, "first_bad": 2}


def test_a_removed_middle_line_is_found():
    history = filled()
    assert history.check([history.lines[0], history.lines[2]])["ok"] is False


def test_cut_off_end_is_found_only_with_the_fingerprint_seen_before():
    history = filled()
    assert history.check(history.lines[:2])["ok"] is True
    assert history.check(history.lines[:2], last_seen=history.head)["ok"] is False


def test_the_button_checks_the_visitor_history_and_shows_that_a_change_is_caught(client):
    agent = client.post("/api/agents/alert-reader/calls").json()
    last = agent["history"][-1]["fingerprint"]
    result = client.post("/api/agents/alert-reader/check-history", json={"last_seen": last}).json()
    assert result["ok"] is True and result["lines"] == len(agent["history"])
    assert result["trial"] == {"changed_line": 2, "caught_at": 2}
