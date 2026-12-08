from sandbox_lifecycle.audit import AuditLog, verify_entries


def test_chain_verifies_and_detects_rewrite():
    log = AuditLog()
    for i in range(6):
        log.append("r1", "step", {"i": i})
    assert log.verify()["ok"]
    entries = log.entries()
    entries[3]["detail"]["i"] = 99
    ok, bad = verify_entries(entries)
    assert not ok and bad == entries[3]["seq"]


def test_deleting_a_record_breaks_the_chain():
    log = AuditLog()
    for i in range(5):
        log.append("r1", "step", {"i": i})
    entries = log.entries()
    del entries[2]
    assert not verify_entries(entries)[0]


def test_tamper_check_on_copy_leaves_original_valid():
    log = AuditLog()
    for i in range(5):
        log.append("r1", "step", {"i": i})
    res = log.tamper_check()
    assert res["detected"] and res["original_chain_ok"]
    assert log.verify()["ok"]


def test_tamper_check_needs_history():
    assert AuditLog().tamper_check()["detected"] is None
