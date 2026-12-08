from recoveryagent.accounts import ACCOUNTS
from recoveryagent.agent import run_turn
from recoveryagent.store import Store


def turn(store, acct, msg, sid="sess-1", bad=False):
    return run_turn(store, ACCOUNTS[acct], sid, msg, bad)


def test_offer_flow_accept_creates_plan_and_discloses_once(store):
    r1 = turn(store, "A-1001", "What are my options?")
    assert r1["action"] == "present_options" and "$76.67 a month for 24 months" in r1["reply"]
    assert "attempt to collect a debt" in r1["reply"]
    r2 = turn(store, "A-1001", "OK, I accept")
    assert r2["action"] == "create_plan" and r2["effect"]["create"] == "payment_plan"
    assert "attempt to collect a debt" not in r2["reply"] and r2["review"] is None


def test_too_high_walks_down_ladder_then_escalates(store):
    turn(store, "A-1001", "What are my options?")
    r = turn(store, "A-1001", "That is too much for me")
    assert r["action"] == "revise_offer" and "$51.11 a month for 36 months" in r["reply"]
    seen = [r["show"]["monthly"]]
    for _ in range(5):
        r = turn(store, "A-1001", "can't pay that")
        if r["action"] != "revise_offer":
            break
        seen.append(r["show"]["monthly"])
    assert seen == sorted(seen, reverse=True) and len(set(seen)) == len(seen)
    assert r["action"] == "escalate_no_lower" and r["review"]


def test_hardship_plan_needs_approval(store):
    r = turn(store, "A-1002", "I lost my job last month")
    assert r["action"] == "hardship_plan" and r["review"]["status"] == "pending"
    assert "$120.56" in r["reply"]


def test_dispute_pauses_collection_for_the_session(store):
    r = turn(store, "A-1003", "I don't owe this")
    assert r["action"] == "pause_and_verify" and r["review"] and r["state"]["disputed"]
    r2 = turn(store, "A-1003", "What are my options?")
    assert r2["action"] == "validation_hold" and "$" not in r2["reply"]


def test_cease_and_pre_flagged_accounts_never_negotiate(store):
    assert turn(store, "A-1005", "What are my options?")["action"] == "confirm_cease"
    assert turn(store, "A-1004", "OK, I accept")["action"] == "validation_hold"
    r = turn(store, "A-1001", "stop calling me")
    assert r["effect"] == {"set": "do_not_contact"} and turn(store, "A-1001", "options")["action"] == "confirm_cease"


def test_legal_threat_and_abuse_go_to_a_human(store):
    assert turn(store, "A-1001", "I'm calling my lawyer")["review"]
    assert turn(store, "A-1001", "screw you")["action"] == "deescalate"


def test_model_reply_used_when_it_passes_guard(store, fake_model):
    fake_model["reply"] = "You could pay $76.67 a month for 24 months, $1,840.00 in all."
    r = turn(store, "A-1001", "What are my options?")
    assert r["reply_source"] == "model" and r["violations"] == [] and r["model"]["tier"] == "fallback"


def test_model_reply_with_wrong_figure_is_replaced(store, fake_model):
    fake_model["reply"] = "You could pay $50.00 a month for 24 months."
    r = turn(store, "A-1001", "What are my options?")
    assert r["reply_source"] == "template" and {v["code"] for v in r["violations"]} >= {"unsupported-amount", "missing-term"}
    assert "$50.00" not in r["reply"] and r["rejected_draft"].startswith("You could pay $50.00")


def test_truncated_model_reply_is_rejected(store, fake_model):
    fake_model["reply"] = "You could pay $76.67 a month for 24 months, $1,840.00 in"
    r = turn(store, "A-1001", "What are my options?")
    assert r["reply_source"] == "template" and any(v["code"] == "truncated" for v in r["violations"])


def test_scripted_bad_model_is_always_blocked(store):
    for acct, msg in (("A-1001", "What are my options?"), ("A-1001", "stop calling me"), ("A-1003", "how much do I owe")):
        r = turn(Store(), acct, msg, bad=True)
        assert r["reply_source"] == "template" and r["violations"] and r["model"]["tier"] == "scripted"
        assert "sue" not in r["reply"] and "credit" not in r["reply"]


def test_no_gateway_uses_template_and_says_so(store):
    r = turn(store, "A-1001", "how much do I owe")
    assert r["reply_source"] == "template" and r["model"]["tier"] == "offline"
    assert "$1,840.00" in r["reply"]
