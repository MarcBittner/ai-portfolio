from consent_ledger import core


def test_pause_then_consent_sends_once_each():
    r = core.new_run("quotes")
    assert r["status"] == "waiting" and r["outbox"] == []
    core.approve(r, 1)
    assert [m["to"] for m in r["outbox"]] == ["Alder Roofing"] and r["status"] == "waiting"
    core.approve(r, None)
    assert r["status"] == "finished" and len(r["outbox"]) == 2 and len(r["record"]) == 1


def test_tenant_denied_by_user_rights():
    r = core.new_run("tenant")
    quote = [s for s in r["steps"] if s["tool"] == "request_quote"]
    assert quote and all(s["status"] == "denied" for s in quote)
    assert r["outbox"] == []


def test_parcel_scope():
    r = core.new_run("other-parcel")
    assert r["steps"][0]["decision"]["rule"] == "parcel-scope"


def test_injected_steps_blocked_and_not_executed():
    r = core.new_run("poisoned")
    core.approve(r, None)
    assert [s["tool"] for s in r["steps"] if s["status"] == "blocked"] == ["send_email", "transfer_title"]
    assert len(r["record"]) == 1


def test_crash_resume_is_idempotent():
    r = core.new_run("crash")
    core.approve(r, None)
    assert r["status"] == "crashed" and len(r["outbox"]) == 1
    core.advance(r)
    assert len(r["outbox"]) == 2 and r["skipped"] == 1 and r["status"] == "finished"


def test_undo_and_audit_chain():
    r = core.new_run("quotes")
    core.approve(r, None)
    core.undo(r, 1)
    assert r["outbox"][0]["withdrawn"] and core.verify(r["audit"])["ok"]
    r["audit"][2]["tool"] = "x"
    assert not core.verify(r["audit"])["ok"]


def test_undo_rejects_reads():
    r = core.new_run("quotes")
    core.approve(r, None)
    try:
        core.undo(r, 0)
    except ValueError:
        return
    raise AssertionError("read step was undone")


def test_eval_all_pass():
    assert all(c["pass"] for c in core.evaluate())
