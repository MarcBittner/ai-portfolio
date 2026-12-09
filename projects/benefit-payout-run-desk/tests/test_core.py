from payout_desk import engine, llm


def test_batch_holds_kyc_and_rejects_bad_account():
    _, s = engine.execute(False, True)
    assert s["held"] == ["R008", "R016", "R024"] and s["rejected"] == 2 and s["paid"] == 19


def test_transient_timeouts_are_retried_with_one_payment():
    run, s = engine.execute(False, True)
    assert s["retried"] == 4 and s["payments"] == 21 and s["rail_calls"] == 25
    assert all(p["attempts"] <= 3 for p in run.payments.values())


def test_double_submit_is_idempotent():
    _, once = engine.execute(False, True)
    _, twice = engine.execute(True, True)
    assert twice["paid_cents"] == once["paid_cents"] and twice["replays_blocked"] == 21
    assert twice["double_paid_cents"] == 0


def test_without_idempotency_pays_twice():
    _, s = engine.execute(True, True, idempotent=False)
    assert s["double_paid_cents"] > 0 and s["payments"] == 42


def test_ledger_balances():
    run, s = engine.execute(False, True)
    assert s["ledger_ok"] and s["in_flight_cents"] == 0
    assert sum(e["cents"] for e in run.ledger if e["debit"] == "paid_out") == s["paid_cents"]


def test_clean_file_reconciles_and_messy_has_four_breaks():
    run, s = engine.execute(False, True)
    assert engine.reconcile(run, engine.bank_file(run, "clean")) == []
    kinds = {b["type"] for b in engine.reconcile(run, engine.bank_file(run, "messy"))}
    assert kinds == {"amount_mismatch", "duplicate_at_bank", "missing_at_bank", "unknown_at_bank"}


def test_check_note():
    facts = "2 breaks out of 19 settled payments: amount mismatch on PAY-002 (ours 240.50, bank 195.50)."
    assert llm.check_note("PAY-002 is off: 240.50 vs 195.50 among 19 payments, 2 breaks.", facts) == []
    assert llm.check_note("PAY-009 is off by 999.", facts)
    assert llm.check_note("Everything reconciles.", facts)
