from aedm import draft, engine


def test_week_one_has_one_cause_for_four_findings():
    cl = engine.clusters(1)
    assert len(cl) == 1 and cl[0]["change"] == "CHG-418"
    assert len(cl[0]["findings"]) == 4 and cl[0]["controls"] == ["C03", "C04"]


def test_latest_week_status_and_drift():
    rows = {r["id"]: r["status"] for r in engine.control_rows(3)}
    assert rows["C09"] == "expiring" and rows["C07"] == "failing" and rows["C01"] == "passing"
    kinds = {c["control"]: c["kind"] for c in engine.drift(3)["changes"]}
    assert kinds["C07"] == "regressed" and kinds["C09"] == "regressed"
    assert {c["control"]: c["kind"] for c in engine.drift(2)["changes"]}["C04"] == "recovered"
    assert engine.drift(0)["since"] is None


def test_open_days_counts_from_first_failure():
    f = next(x for x in engine.findings(3) if x["resource"] == "exports-eu-1" or x["resource"] == "audit-archive-2")
    assert f["first_seen"] == "2026-11-23" and f["open_days"] == 14


def test_missing_field_fails_and_selftest_passes():
    c = engine.BY_ID["C03"]
    assert engine.test_resource(c, {})[0] is False
    assert all(r["ok"] for r in engine.selftest())


def test_retrieval_by_keyword_and_framework_reference():
    assert engine.retrieve("Is MFA enforced for the console?") == ["C01"]
    assert "C07" in engine.retrieve("Evidence for SOC 2 CC6.6 network restrictions")


def test_request_plans():
    assert engine.request_plan(3, "Is the company FedRAMP authorized?")["kind"] == "authorization"
    assert engine.request_plan(3, "What is the holiday policy?")["kind"] == "no-evidence"
    p = engine.request_plan(3, "Show evidence that customer data in S3 is encrypted at rest")
    assert p["kind"] == "evidence" and "failing: audit-archive-2" in p["facts"][0]


def test_labelled_requests_all_routed():
    ev = engine.evalset()
    assert ev["ok"], [r for r in ev["rows"] if not r["ok"]]


def test_trend_is_consistent_with_rows():
    t = engine.trend()
    assert len(t) == 4 and t[3]["failing"] == 6 and t[0]["failing"] == 0


def test_verifiers():
    c = engine.clusters(1)[0]
    assert "[C03, C04]" in draft.note_facts(c) and "CHG-418" in draft.note_facts(c)
    assert draft.verify_note("Platform should re-enable encryption on the buckets this week.", c)[0]
    assert draft.verify_note("Platform should re-apply the storage settings to audit-archive-2.", c)[0]
    assert not draft.verify_note("Platform should re-apply the settings within 99 days.", c)[0]
    assert not draft.verify_note("Platform should decrypt the buckets.", c)[0]
    assert not draft.verify_note("Security should look at it.", c)[0]
    assert not draft.verify_note("Platform should fix it [C03]. Then report back.", c)[0]
    plan = engine.request_plan(3, "Show evidence that customer data in S3 is encrypted at rest")
    cid = plan["tests"][0]
    assert draft.verify_answer(f"One bucket fails encryption [{cid}]. Platform owns the fix.", plan)[0]
    assert not draft.verify_answer(f"Everything passes [{cid}].", plan)[0]
    assert not draft.verify_answer("One bucket fails.", plan)[0]
