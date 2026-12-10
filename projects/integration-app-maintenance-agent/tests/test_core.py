import pytest

from appcare import agent, evaluate, gate, metrics
from appcare.catalog import TICKETS


@pytest.mark.parametrize("tid,verdict", [
    ("APP-101", "READY_FOR_REVIEW"), ("APP-102", "PARTNER_REVIEW"), ("APP-103", "READY_FOR_REVIEW"),
    ("APP-104", "READY_FOR_REVIEW"), ("APP-105", "READY_FOR_REVIEW"),
])
def test_agent_repairs_each_ticket_including_hidden_cases(tid, verdict):
    t = TICKETS[tid]
    assert gate.run(t, t.manifest)["verdict"] == "BLOCKED"
    out = agent.repair(t)
    assert out["result"]["verdict"] == verdict, out["result"]["checks"]
    assert out["steps"] and out["pr"]["diff"]


def test_turning_off_signatures_is_blocked():
    t = TICKETS["APP-104"]
    r = gate.run(t, {**t.manifest, "verify_signature": False})
    failed = {c["name"] for c in r["checks"] if not c["ok"]}
    assert {"signature verification stays on", "forged webhook is rejected"} <= failed


def test_load_test_needs_both_fixes():
    t = TICKETS["APP-103"]
    assert not gate.load_test({**t.manifest, "cache_lookups": True}, t.peak_per_min)["ok"]
    assert gate.load_test({**t.manifest, "cache_lookups": True, "batch_writes": True}, t.peak_per_min)["ok"]


def test_eval_reports_its_one_known_miss():
    e = evaluate.run()
    assert [r["patch"] for r in e["rows"] if not r["ok"]] == ["dedupe on email, loses second courses"]
    assert e["bad_let_through_by_tests_only"] > e["bad_let_through_by_gate"] == 1


def test_merging_frees_hours():
    assert metrics.report({"APP-101"})["open_hours"] > metrics.report(set())["open_hours"]


@pytest.mark.parametrize("text", ["no json", '{"map": {}}', '{"map": {"email": 3}}', '{"map": {"email": "a"}, "when": "x"}'])
def test_bad_model_replies_are_rejected(text):
    assert agent.parse_proposal(text) is None


def test_model_reply_in_prose_is_parsed_and_gated():
    got = agent.parse_proposal('Sure: {"map": {"email": "buyer.contact.email"}, "when": null} done')
    assert got == {"map": {"email": "buyer.contact.email"}, "when": None}
