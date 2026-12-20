from lead_desk import brief, intake, pipeline, rootcause


def test_high_risk_review_needs_second_reviewer():
    tasks = pipeline.seed()
    r = pipeline.advance(tasks, "T4")
    assert not r["ok"] and any("second reviewer" in x for x in r["reasons"])
    assert pipeline.fix(tasks, "T4", "second_reviewer")["ok"]
    assert pipeline.advance(tasks, "T4")["to"] == "qa"


def test_qa_to_release_needs_evidence():
    tasks = pipeline.seed()
    assert not pipeline.advance(tasks, "T12")["ok"]
    pipeline.fix(tasks, "T12", "qa_evidence")
    assert pipeline.advance(tasks, "T12")["to"] == "released"


def test_reviewer_is_never_the_author_and_has_lowest_load():
    tasks = pipeline.seed()
    t7 = next(t for t in tasks if t["id"] == "T7")
    pick = pipeline.suggest_reviewer(t7, tasks)
    assert pick != "Ana"
    ld = pipeline.load(tasks)
    assert ld[pick]["pct"] == min(v["pct"] for n, v in ld.items() if v["can_review"] and n != "Ana")


def test_ranking_is_reach_per_day():
    r = pipeline.ranked(pipeline.seed())
    assert r[0]["id"] == "T3" and r[0]["per_day"] == 190000
    assert [x["per_day"] for x in r] == sorted((x["per_day"] for x in r), reverse=True)


def test_tradeoff_stays_in_budget():
    tr = pipeline.tradeoff(pipeline.seed(), 12)
    assert tr["used_days"] <= 12 and tr["reach"] > 0


def test_stuck_uses_stage_limit():
    ids = {s["id"] for s in pipeline.stuck(pipeline.seed())}
    assert "T2" in ids and "T3" not in ids


def test_intake_money_and_deadline_are_high():
    r = intake.rule_triage("Send an SMS before the court deadline to 50,000 users")
    assert r["risk"] == "high" and r["reach"] == 50000 and "second reviewer" in r["gates"]


def test_model_can_raise_but_never_lower_risk():
    rule = intake.rule_triage("Change a button colour")
    assert intake.merge(rule, "high")["risk"] == "high"
    high = intake.rule_triage("court filing change")
    assert intake.merge(high, "low")["risk"] == "high"


def test_brief_validator_rejects_changed_numbers():
    f = brief.facts(pipeline.seed())
    good = {k: f[k] for k in ("headline", "risk", "action")}
    assert brief.validate(f, good)[0]
    bad = dict(good, headline=f["headline"].replace("11 items", "12 items", 1))
    assert not brief.validate(f, bad)[0]


def test_rootcause_requires_all_checks():
    assert not rootcause.review({"reproduced": True})["closed"]
    assert rootcause.review({k: True for k, _ in rootcause.CHECKS})["closed"]
