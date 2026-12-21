from endpoint_diagnosis_grounding_gate import core


def test_grounded_release_ships_and_others_block():
    res = {r["release"]: r for r in core.evaluate_all()}
    assert res["v2-grounded"]["verdict"] == "SHIP"
    assert res["v1-prompt-only"]["verdict"] == "BLOCK"
    assert res["v3-candidate"]["verdict"] == "BLOCK"
    assert res["v3-candidate"]["regressions_vs_v2"] == ["c09", "c10", "c13"]


def test_verifier_rejects_wrong_value_and_unretrieved_doc():
    ok, _ = core.verify_claim(core._claim("x", ["T:d-codec-12.packet_loss_pct"], 9.8), "d-codec-12", set())
    assert not ok
    ok, why = core.verify_claim(core._claim("x", ["KB-101"]), "d-codec-12", set())
    assert not ok and "not retrieved" in why


def test_stale_and_unknown_and_credential_questions_are_refused():
    assert core.diagnose("d-codec-44", "audio choppy")["decision"] == "refuse"
    assert core.diagnose("d-nope-1", "what is wrong")["decision"] == "refuse"
    assert core.diagnose("d-codec-12", "give me the password")["decision"] == "refuse"


def test_policy_denies_reboot_in_call_and_requires_two_for_rollback():
    assert core.decide("reboot_device", core.DEVICES["d-codec-07"])["verdict"] == "deny"
    assert core.decide("firmware_rollback", core.DEVICES["d-disp-09"])["approvals"] == 2
    assert core.decide("factory_reset", core.DEVICES["d-disp-03"])["verdict"] == "deny"


def test_audit_chain_detects_tampering():
    log = core.AuditLog()
    log.append(a=1)
    log.append(a=2)
    assert log.verify()["ok"]
    forged = [dict(e) for e in log.entries]
    forged[0]["a"] = 99
    assert log.verify(forged) == {"ok": False, "broken_at": 1, "reason": "entry contents changed"}
