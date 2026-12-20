from support_floor_copilot.agent import checks, snapshot

ASK = {"move": "ask", "overtime": "ask"}


def pending_ids(d):
    return [a["id"] for a in d["pending"]]


def test_single_odd_interval_is_held_not_acted_on():
    d = snapshot("chat-surge", 7, ASK, {})
    assert d["pending"] == []
    assert any(f["level"] == "watch" and f["queue"] == "chat" for f in d["findings"])


def test_confirmed_surge_proposes_a_move_from_the_queue_with_room():
    d = snapshot("chat-surge", 8, ASK, {})
    move = d["pending"][0]
    assert (move["kind"], move["from"], move["queue"]) == ("move", "email", "chat")
    assert move["wait_after"] < move["wait_before"]
    assert move["saw"] and move["why"]


def test_approving_the_move_changes_the_roster_and_helps():
    base = snapshot("chat-surge", 12, ASK, {})
    acted = snapshot("chat-surge", 12, ASK, {"8:move:chat:ravi": "approve"})
    assert any(r["id"] == "ravi" and r["queue"] == "chat" for r in acted["roster"])
    assert acted["over_target"] < base["over_target"]
    assert any(e["kind"] == "applied" and e["by"] == "operator" for e in acted["log"])


def test_auto_mode_applies_without_asking_and_logs_it():
    d = snapshot("chat-surge", 8, {"move": "auto", "overtime": "ask"}, {})
    assert all(a["kind"] != "move" for a in d["pending"])
    assert any(e["kind"] == "applied" and e["by"] == "agent" for e in d["log"])


def test_off_mode_only_reports():
    d = snapshot("chat-surge", 8, {"move": "off", "overtime": "off"}, {})
    assert d["pending"] == []
    assert not any(e["kind"] == "applied" for e in d["log"])


def test_phone_minimum_blocks_a_move_out_of_phone():
    d = snapshot("sick-calls", 4, ASK, {})
    assert pending_ids(d)[0] == "4:move:phone:dee"
    assert all(a.get("from") != "phone" for a in d["pending"])


def test_stale_feed_blocks_action_and_says_so():
    d = snapshot("bad-feed", 11, ASK, {})
    assert any(f["level"] == "blind" and f["queue"] == "chat" for f in d["findings"])
    assert all(a["queue"] != "chat" for a in d["pending"])


def test_one_interval_glitch_is_ignored_once_it_does_not_repeat():
    d = snapshot("bad-feed", 12, ASK, {})
    assert all(a["queue"] != "email" for a in d["pending"])
    assert any("glitch" in f["text"] for f in d["findings"])


def test_unanswered_action_is_logged_as_expired():
    d = snapshot("chat-surge", 10, ASK, {})
    assert any(e["kind"] == "expired" for e in d["log"])


def test_built_in_checks_pass():
    assert all(c["ok"] for c in checks())
