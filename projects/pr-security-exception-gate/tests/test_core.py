from datetime import date

from pr_security_exception_gate import core, evaluate

DAY = date(2026, 12, 10)
LODASH = "dep:lodash:CVE-2021-23337"


def exc(**kw):
    base = {"finding": LODASH, "owner": "mei@example.com", "reason": "not used", "ticket": "SEC-1", "expires_in_days": 21}
    return {**base, **kw}


def test_clean_pr_passes():
    assert core.gate("PR-412", [], DAY)["verdict"] == "pass"


def test_high_dependency_blocks_without_exception():
    r = core.gate("PR-421", [], DAY)
    assert r["verdict"] == "fail" and r["blocking"] == ["F1"]
    assert r["findings"][1]["status"] == "warn"


def test_valid_exception_passes_with_exceptions():
    r = core.gate("PR-421", [exc()], DAY)
    assert r["verdict"] == "pass-with-exceptions" and r["excepted"] == ["F1"]


def test_exception_needs_owner_ticket_reason_and_expiry():
    for bad, word in [({"owner": ""}, "owner"), ({"ticket": ""}, "ticket"), ({"reason": " "}, "reason"),
                      ({"expires_in_days": None}, "expiry"), ({"expires_in_days": -1}, "expired"),
                      ({"expires_in_days": 45}, "at most 30")]:
        r = core.gate("PR-421", [exc(**bad)], DAY)
        assert r["verdict"] == "fail", bad
        assert any(word in p for p in r["findings"][0]["exception"]["problems"]), bad


def test_critical_allows_shorter_exception_than_high():
    f = core.PRS["PR-418"]["findings"][1]
    assert f["severity"] == "critical"
    assert core.validate_exception(exc(finding=f["key"], expires_in_days=20), f, DAY)
    assert not core.validate_exception(exc(finding=f["key"], expires_in_days=14), f, DAY)


def test_verified_secret_cannot_be_excepted_but_unverified_can():
    live = core.PRS["PR-37"]["findings"][0]
    r = core.gate("PR-37", [exc(finding=live["key"], expires_in_days=3)], DAY)
    assert r["verdict"] == "fail"
    fixture = core.PRS["PR-39"]["findings"][0]
    assert core.gate("PR-39", [exc(finding=fixture["key"], expires_in_days=3)], DAY)["verdict"] == "pass-with-exceptions"


def test_absolute_expiry_date():
    assert core.gate("PR-421", [exc(expires_in_days=None, expires="2026-12-20")], DAY)["verdict"] == "pass-with-exceptions"
    assert core.gate("PR-421", [exc(expires_in_days=None, expires="not-a-date")], DAY)["verdict"] == "fail"


def test_evidence_chain_detects_tampering():
    log = core.EvidenceLog()
    log.append(core.gate("PR-418", [], DAY))
    log.append(core.gate("PR-421", [exc()], DAY))
    assert log.verify_chain() and log.records[1]["prev"] == log.records[0]["hash"]
    assert log.records[1]["exceptions"][0]["owner"] == "mei@example.com"
    log.records[0]["verdict"] = "pass"
    assert not log.verify_chain()


def test_verify_rejects_citations_outside_failing_set():
    assert core.verify("WHY: [F1] is old\nFIX: upgrade [F1]", {"F1"})["valid"]
    assert not core.verify("WHY: [F2] bad", {"F1"})["valid"]
    assert not core.verify("WHY: no ids", {"F1"})["valid"]


def test_eval_meets_baseline():
    assert evaluate.run()["overall"] >= evaluate.load_baseline()["overall"]
