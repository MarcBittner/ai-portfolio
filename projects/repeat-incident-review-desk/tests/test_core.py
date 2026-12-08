from datetime import date

from rird import draft, engine
from rird.library import ACTIONS, INCIDENTS


def a(i):
    return engine.analyse(engine.BY_ID[i])


def test_replay_matches_labels():
    rows = engine.replay()
    assert [r for r in rows if not r["ok"]] == []
    assert len(rows) == len(INCIDENTS)


def test_n1_names_the_open_action_and_its_lateness():
    f = a("N1")["factors"][0]
    bad = f["unverified"]
    assert [r["action"] for r in bad] == ["A01"]
    assert bad[0]["late_days"] == (date(2026, 11, 12) - date(2026, 4, 15)).days


def test_status_depends_on_date():
    act = next(x for x in ACTIONS if x["id"] == "A06")
    assert engine.status_at(act, date(2026, 8, 20)) == "overdue"
    assert engine.status_at(act, date(2026, 9, 3)) == "closed-unverified"
    assert engine.status_at(next(x for x in ACTIONS if x["id"] == "A04"), date(2026, 5, 24)) == "closed-unverified"


def test_worst_factor_wins_and_new_has_no_priors():
    assert a("N3")["verdict"] == "PROCESS"
    assert [f["verdict"] for f in a("N3")["factors"]] == ["PROCESS", "PROCESS"]
    assert a("N4")["verdict"] == "NEW" and a("N4")["factors"][0]["priors"] == []


def test_soc2_late_postmortem_and_missing_notice():
    assert [s["control"] for s in engine.soc2(engine.BY_ID["N1"]) if not s["ok"]] == ["CC7.5"]
    assert [s["item"] for s in engine.soc2(engine.BY_ID["N2"]) if not s["ok"]] == ["Customers notified (Sev 1-2)"]
    assert all(s["ok"] for s in engine.soc2(engine.BY_ID["N4"]))


def test_business_days_skip_weekends():
    assert engine.business_days_after(date(2026, 11, 13), 5) == date(2026, 11, 20)
    assert engine.business_days_after(date(2026, 11, 14), 1) == date(2026, 11, 16)


def test_agent_review():
    assert engine.agent_review(engine.BY_ID["N3"])["ok"] is False
    assert engine.agent_review(engine.BY_ID["N1"]) is None
    assert engine.agent_review({"change": {"author": "agent", "operator": "x", "reviewers": ["y"]}})["ok"] is True


def test_oncall_flags_the_overloaded_two():
    assert [p["who"] for p in engine.oncall() if p["flag"]] == ["engineer-1", "engineer-4"]


def test_open_actions_sorted_by_lateness():
    rows = engine.open_actions()
    assert rows[0]["id"] == "A01" and {r["id"] for r in rows} == {"A01", "A07", "A06", "A08"}
    assert [r["late_days"] for r in rows] == sorted((r["late_days"] for r in rows), reverse=True)


def test_lint_cases():
    assert all(c["ok"] for c in engine.lint_cases())
    assert "relies on people being careful ('be more careful')" in engine.lint_action("Be more careful")["failures"]


def test_draft_verify():
    n1, n2, n4 = a("N1"), a("N2"), a("N4")
    assert draft.verify("This repeats [P01] as [A01] stayed open. Verification adds the limit and a load test.", n1)[0]
    assert not draft.verify("Human error [P01] [A01]. Verification adds a limit.", n1)[0]
    assert not draft.verify("Repeats [P01] [A99]. Verification adds a limit.", n1)[0]
    assert not draft.verify("Repeats [P01]. Verification adds a limit.", n1)[0]
    assert draft.verify("A verified fix [A09] [P09] covered too little. Platform adds a coverage check.", n2)[0]
    assert not draft.verify("Expired again [A09] [P09]. Platform adds an alert.", n2)[0]
    assert draft.verify("Ordering was never guaranteed. Platform adds an ordering check.", n4)[0]
    assert not draft.verify("This repeats [P09]. Platform adds a check.", n4)[0]
