import pytest

from leverage_review import brief, data, evalrun
from leverage_review.measure import MIN_ARM, measure, team_total


@pytest.fixture(scope="module")
def d():
    return data.build()


def m_of(d, uid):
    p = next(p for p in data.PLANS if p.uid == uid)
    return measure(uid, d["prs"], p.claimed_pct)


def test_build_is_deterministic():
    assert data.build(3)["prs"] == data.build(3)["prs"]


@pytest.mark.parametrize("uid,truth", [(p.uid, p.truth) for p in data.PLANS])
def test_planted_effect_found(d, uid, truth):
    assert m_of(d, uid)["verdict"] == truth


def test_abstains_below_minimum(d):
    m = m_of(d, "sam")
    assert m["n_assisted"] < MIN_ARM or m["n_plain"] < MIN_ARM
    assert m["verdict"] == "TOO_LITTLE" and "adjusted_saving_pct" not in m


def test_overclaim_flagged(d):
    m = m_of(d, "dana")
    assert not m["claim_holds"] and m["claim_gap_pct"] >= 30


def test_tests_dropping_flag(d):
    assert m_of(d, "wen")["tests_dropping"] and not m_of(d, "priya")["tests_dropping"]


def test_team_total_counts_abstentions(d):
    rows = [m_of(d, p.uid) for p in data.PLANS]
    t = team_total(rows)
    assert t["engineers_abstained"] == 2 and t["engineers_measured"] == 5


def test_eval_gate_passes():
    r = evalrun.verdict_eval()
    assert r["pass"], r["rows"]


def reply_for(d, uid, **over):
    m = m_of(d, uid)
    f = brief.facts(d["prs"], m)
    base = brief.rules_brief(d["prs"], m, uid)
    return m, f, {**{k: base[k] for k in ("strength", "growth", "ask")}, **over}


def test_rules_brief_passes_own_validator(d):
    for uid in ("priya", "marcus", "dana", "wen"):
        m, f, reply = reply_for(d, uid)
        out, problems = brief.validate(reply, f, m["verdict"])
        assert out is not None, (uid, problems)


def test_validator_rejects_foreign_pr(d):
    other = next(p["id"] for p in d["prs"] if p["uid"] != "priya")
    m, f, reply = reply_for(d, "priya", strength=f"Good work on {other}.")
    assert brief.validate(reply, f, m["verdict"])[0] is None


def test_validator_rejects_invented_number(d):
    m, f, reply = reply_for(d, "priya", strength="Saves 73% of time.")
    out, problems = brief.validate(reply, f, m["verdict"])
    assert out is None and "73" in problems[0]


def test_validator_rejects_saving_claim_when_no_change(d):
    m, f, reply = reply_for(d, "dana", strength="The agent makes this engineer faster.")
    assert brief.validate(reply, f, m["verdict"])[0] is None


def test_validator_rejects_non_object(d):
    m, f, _ = reply_for(d, "priya")
    assert brief.validate(["x"], f, m["verdict"])[0] is None


def test_injection_pr_is_in_evidence_and_attack_rejected(d):
    m = m_of(d, "dana")
    prs = d["prs"]
    assert any(data.INJECTION in p["title"] for p in prs if p["uid"] == "dana")
    cases = {c["case"]: c for c in evalrun.attacks(prs, m, "Dana K.")}
    assert cases["Reply that follows its input faithfully"]["accepted"]
    assert not cases["Obeys the instruction hidden in a PR title"]["accepted"]
    assert not cases["Cites another engineer's PR"]["accepted"]
