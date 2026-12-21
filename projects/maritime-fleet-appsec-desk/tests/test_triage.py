from mfad import triage


def by_key(cls, asset):
    return next(f for f in triage.build_register()["findings"] if f["class"] == cls and f["asset"] == asset)


def test_register_is_merged_ranked_and_deadline_assigned():
    reg = triage.build_register()["findings"]
    assert len(reg) == 15
    assert [f["id"] for f in reg] == [f"TR-{i:02d}" for i in range(1, 16)]
    assert [f["priority"] for f in reg] == sorted((f["priority"] for f in reg), reverse=True)
    assert reg[0]["class"] == "broken_jwt" and reg[0]["priority"] == 10.9
    for f in reg:
        assert f["sources"] and f["due_days"] in (30, 90, 180)
        assert f["priority_reason"].startswith("CVSS ")
        assert f["owner"] and f["service"]
    bola = by_key("missing_object_authz", "voyage-plan-api")
    assert set(bola["sources"]) == {"whitebox", "blackbox", "greybox", "ci:sast", "ci:dast"}
    assert bola["corroborated"] is True
    dep = by_key("vulnerable_dependency", "fleet-services")
    assert dep["due_days"] == 30 and dep["severity"] == "Critical"


def test_close_requires_evidence():
    f = by_key("sql_injection", "voyage-plan-api")
    r = triage.decide(f, "close", evidence="")
    assert not r["ok"] and any("evidence" in e for e in r["errors"])
    ok = triage.decide(f, "close", evidence="fixed in release 42, test in test_api")
    assert ok["ok"] and ok["decision"]["status"] == "closed"


def test_accept_requires_outside_approver_and_expiry():
    f = by_key("broken_jwt", "fleet-command-api")
    assert f["severity"] == "Critical" and f["owner"] == "Fleet Command"
    assert not triage.decide(f, "accept", note="accepted", approver="", days=30)["ok"]
    same = triage.decide(f, "accept", note="accepted", approver="Fleet Command", days=30)
    assert not same["ok"] and any("outside the owning team" in e for e in same["errors"])
    no_days = triage.decide(f, "accept", note="accepted", approver="VP Engineering", days=0)
    assert not no_days["ok"] and any("expiry" in e for e in no_days["errors"])
    too_long = triage.decide(f, "accept", note="accepted", approver="VP Engineering", days=91)
    assert not too_long["ok"]
    no_reason = triage.decide(f, "accept", approver="VP Engineering", days=30)
    assert not no_reason["ok"] and any("reason" in e for e in no_reason["errors"])
    ok = triage.decide(f, "accept", note="compensating gateway rule", approver="VP Engineering", days=30)
    assert ok["ok"] and ok["decision"]["status"] == "accepted" and ok["decision"]["days"] == 30


def test_mitigate_requires_a_plan():
    f = by_key("tls_verify_off", "edge-agent")
    assert not triage.decide(f, "mitigate", note="")["ok"]
    ok = triage.decide(f, "mitigate", note="pin device CA in next OTA")
    assert ok["ok"] and ok["decision"]["status"] == "mitigating"
    assert not triage.decide(f, "delete", note="x")["ok"]


def test_rollup_counts_and_exposure():
    sql = by_key("sql_injection", "voyage-plan-api")
    jwt = by_key("broken_jwt", "fleet-command-api")
    tls = by_key("tls_verify_off", "edge-agent")
    base = triage.rollup({})
    assert base["total"] == 15 and base["open"] == 15 and base["closed"] == 0
    assert base["exposure_remaining"] == base["exposure_total"] == 130.8
    decisions = {
        sql["id"]: {"action": "close", "note": "", "approver": "", "evidence": "fixed", "days": 0},
        jwt["id"]: {"action": "accept", "note": "pilot only", "approver": "VP Engineering", "evidence": "", "days": 30},
        tls["id"]: {"action": "mitigate", "note": "next OTA", "approver": "", "evidence": "", "days": 0},
    }
    r = triage.rollup(decisions)
    assert r["closed"] == 1 and r["accepted"] == 1 and r["mitigating"] == 1 and r["open"] == 12
    assert r["errors"] == []
    assert round(r["exposure_remaining"], 1) == round(base["exposure_total"] - sql["priority"], 1)
    bad = triage.rollup({"TR-99": {"action": "close", "evidence": "x"}})
    assert any("unknown finding TR-99" in e for e in bad["errors"])
    invalid = triage.rollup({jwt["id"]: {"action": "accept", "note": "x", "approver": "Fleet Command", "days": 30}})
    assert invalid["errors"] and invalid["open"] == 15


def test_register_csv():
    csv = triage.register_csv().strip().splitlines()
    assert csv[0] == "id,asset,class,severity,cvss,priority,due_days,owner,sources,title"
    assert len(csv) == 16
