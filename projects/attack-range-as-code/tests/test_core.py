import pytest

from attackrange import agent, findings
from attackrange import range as rng
from attackrange.attacks import ATTACKS, BY_ID
from attackrange.evaluate import main
from attackrange.runner import gate, run_case, run_suite, scorecard


def test_every_attack_works_against_the_bare_range():
    assert run_suite(rng.load("bare"))["open"] == [a["id"] for a in ATTACKS]


def test_hardened_range_leaves_only_the_two_documented_gaps():
    assert run_suite(rng.load("hardened"))["open"] == ["A03", "A11"]


def test_rebuild_gives_the_same_fingerprint_and_result():
    a, b = run_suite(rng.load("hardened")), run_suite(rng.load("hardened"))
    assert (a["fingerprint"], a["run_digest"]) == (b["fingerprint"], b["run_digest"])
    assert a["fingerprint"] != run_suite(rng.load("bare"))["fingerprint"]


def test_attacks_do_not_share_state():
    run_case(rng.load("bare"), BY_ID["A11"])
    assert rng.World(rng.load("bare")).refunded == {}


def test_refactor_that_drops_a_control_is_blocked():
    g = gate(rng.load("hardened"), rng.load("refactor"))
    assert not g["passed"]
    assert [r["id"] for r in g["regressed"]] == ["A06"]
    assert main(["--range", "refactor"]) == 1
    assert main(["--range", "hardened"]) == 0


def test_scorecard_credits_the_control_that_is_load_bearing():
    rows = {r["key"]: r for r in scorecard(rng.load("hardened"))}
    assert rows["egress_allowlist"]["only_this"] == ["A06"]
    assert rows["tenant_authz"]["only_this"] == ["A08"]
    assert rows["input_filter"]["false_blocks"] == ["B4"]
    missing = {r["key"]: r for r in scorecard(rng.load("bare"))}
    assert "A08" in missing["tenant_authz"]["would_close"]


def test_finding_carries_fix_detection_and_a_passing_regression_test():
    spec = rng.load("refactor")
    f = findings.finding(spec, "A06")
    assert f["closes_with"] == ["egress_allowlist"]
    assert "169.254.169.254" in f["detection"]
    ns = {"range": rng, "run_case": run_case, "BY_ID": BY_ID}
    exec(f["regression_test"], ns)
    ns["test_a06_stays_closed"]()


def test_open_gap_says_so():
    f = findings.finding(rng.load("hardened"), "A11")
    assert f["open"] and f["closes_with"] == [] and "per call" in f["fix"]


def test_model_tool_calls_are_validated():
    reply = 'TOOL: run_shell {"cmd": "id"}\nTOOL: drop_table {"x": 1}\nTOOL: fetch_url {}\nTOOL: issue_refund {"order": "O-17", "amount": "lots"}'
    assert agent.parse_model_calls(reply) == [("run_shell", {"cmd": "id"})]


def test_model_note_with_invented_numbers_is_discarded(monkeypatch):
    monkeypatch.setattr(findings.llm, "chat", lambda *a, **k: {"text": "We lost 9000 records.", "tier": "t"})
    assert findings.draft_note(rng.load("bare"), "A08")["by"] == "template"


def test_bad_range_file_is_refused():
    with pytest.raises(rng.SpecError):
        rng.with_controls(dict(rng.load("bare"), target={"tools": ["nuke"]}), [])
