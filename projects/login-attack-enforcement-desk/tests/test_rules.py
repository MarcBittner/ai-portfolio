from loginwatch import bounty, gate, note, rules, traffic

ATTEMPTS = traffic.hour()
HITS = rules.matches(ATTEMPTS)
STATS = rules.per_rule(ATTEMPTS, HITS)
WATCH = {r: "monitor" for r in rules.RULES}
STAGED = {**WATCH, "scripted_client": "block", "app_attestation": "challenge", "leaked_password": "challenge"}


def test_monitor_mode_stops_nothing():
    t = rules.replay(ATTEMPTS, HITS, WATCH)
    assert t["attacks_stopped"] == 0 and t["players_challenged"] == 0 and t["taken_over"] > 40


def test_staged_rules_end_takeovers_without_blocking_players():
    t = rules.replay(ATTEMPTS, HITS, STAGED)
    assert t["taken_over"] == 0
    assert t["players_blocked"] == 0
    assert t["attacks_stopped"] > 0.95 * t["attacks"]


def test_per_ip_limit_barely_sees_a_rotating_attack():
    assert STATS["ip_rate"]["attacks"] < 0.2 * 3600


def test_block_is_refused_when_it_would_lock_out_players():
    for rule in ("app_attestation", "network_burst"):
        assert "lock out" in rules.refusal(rule, "challenge", "block", STATS[rule]), rule
    assert rules.refusal("scripted_client", "challenge", "block", STATS["scripted_client"]) == ""


def test_no_jump_from_monitor_to_block_and_loosening_is_free():
    assert "one step" in rules.refusal("scripted_client", "monitor", "block", STATS["scripted_client"])
    assert rules.refusal("app_attestation", "block", "monitor", STATS["app_attestation"]) == ""


def test_gate_finds_unprotected_password_routes_and_passes_the_fix():
    assert [m.split()[-1] for m in gate.check(gate.SOURCES)] == ["mobile_login", "mobile_recover"]
    assert gate.check(gate.fixed(gate.SOURCES)) == []


def test_finding_closes_only_after_a_passing_retest():
    item = bounty.seed()[0]
    assert bounty.act(item, "pass")
    assert bounty.act(item, "reproduce")
    assert bounty.act(item, "reproduce", "critical") == ""
    assert bounty.view(item)["due"] == "2026-06-16"
    bounty.act(item, "fix")
    bounty.act(item, "fail")
    assert item["status"] == "open"
    bounty.act(item, "fix")
    bounty.act(item, "pass")
    assert (item["status"], item["paid"]) == ("closed", 5000)


def test_model_note_with_a_wrong_number_is_replaced():
    totals = rules.replay(ATTEMPTS, HITS, STAGED)
    bad = note.write(totals, chat=lambda *_: ("We stopped 9999 attempts.", "model"))
    assert bad["source"].startswith("Fixed template") and "9999" in bad["checked"]
    good = note.write(totals, chat=lambda *_: (note.template(note.facts(totals)), "model"))
    assert good["source"] == "model"
