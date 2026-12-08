from recoveryagent.accounts import ACCOUNTS
from recoveryagent.decide import contact_decision, offer_label, posterior_mean, settlement_candidates


def test_cease_and_dispute_block_outreach():
    assert contact_decision(ACCOUNTS["A-1005"])["action"] == "no_contact"
    d = contact_decision(ACCOUNTS["A-1004"])
    assert d["action"] == "validation_only" and not d["allowed"] and d["options"] == []


def test_local_window_uses_tz_offset():
    d = contact_decision(ACCOUNTS["A-1002"])
    assert d["local_time"] == "Tue 07:30" and d["in_window"] is False
    assert contact_decision(ACCOUNTS["A-1001"])["local_time"] == "Tue 10:30"


def test_send_times_are_inside_window_and_in_future():
    for a in ACCOUNTS.values():
        for o in contact_decision(a)["options"]:
            assert o["wait_hours"] >= 0
            h = int(o["send_at_utc"][11:13]) + a.tz_offset
            assert 8 <= h % 24 < 21


def test_call_cap_removes_calls():
    d = contact_decision(ACCOUNTS["A-1006"])
    assert all(o["channel"] != "call" for o in d["options"]) and d["blocked"]


def test_preferred_channel_restricts():
    assert {o["channel"] for o in contact_decision(ACCOUNTS["A-1001"])["options"]} == {"sms"}


def test_posterior_mean_hand_computed():
    assert abs(posterior_mean("early", "sms", "evening") - (1 + 18) / 62) < 1e-9


def test_settlement_hand_computed_and_floors():
    c = settlement_candidates(ACCOUNTS["A-1003"])[0]
    assert (c["kind"], c["total"]) == ("lump", 828.0)
    d = settlement_candidates(ACCOUNTS["A-1001"])[0]
    assert (d["months"], d["monthly"], d["total"]) == (24, 76.67, 1840.0)
    for a in ACCOUNTS.values():
        for x in settlement_candidates(a):
            assert x["within_floor"]


def test_ranking_is_by_expected_recovery_and_rejects_trail():
    for a in ACCOUNTS.values():
        s = settlement_candidates(a)
        ok = [x for x in s if "rejected" not in x]
        assert [x["expected_recovery"] for x in ok] == sorted((x["expected_recovery"] for x in ok), reverse=True)
        assert s[: len(ok)] == ok


def test_hardship_plan_needs_review_and_is_only_option():
    ok = [x for x in settlement_candidates(ACCOUNTS["A-1002"]) if "rejected" not in x]
    assert len(ok) == 1 and ok[0]["months"] == 36 and ok[0]["needs_review"]
    assert offer_label(ok[0]).startswith("$120.56 a month for 36 months")
