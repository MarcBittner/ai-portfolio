from lakehouse_agent import agent, evals, genie, lakehouse


def test_bad_rows_quarantined_and_incremental_merge():
    db, rep = lakehouse.build(2)
    rules = {e["rule"]: e["failed"] for e in rep["expectations"]}
    assert rules["id is not null"] == 1 and rules["owner_email is a valid address"] == 1
    assert rules["one row per id, newest updated_at wins"] == 2
    assert db.execute("SELECT owner_email FROM silver.companies WHERE id='C002'").fetchone()[0] == "owner9@example.com"
    assert db.execute("SELECT COUNT(*) FROM silver.companies WHERE id='C031'").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM silver.tickets WHERE ticket_id='T9999'").fetchone()[0] == 0


def test_genie_refuses_unknown_and_never_writes():
    db, _ = lakehouse.build(1)
    assert not genie.ask(db, "What is the weather?")["answered"]
    assert genie.ask(db, "which plan has the most overdue invoices")["rows"]
    assert all("select" in q["sql"].lower() and not genie.FORBIDDEN.search(q["sql"]) for q in genie.QUESTIONS)


def test_payout_tickets_are_resolved_wrongly_without_the_rule():
    db, _ = lakehouse.build(2)
    base = evals.evaluate(db, agent.RULES)
    assert [w["week"] for w in base["weeks"] if w["accuracy"] < evals.ACC_FLOOR] == [5, 6]
    assert {a["kind"] for a in base["alerts"]} == {"accuracy", "wrong_resolution", "drift"}
    assert all(w["unseen_rate"] == 0 for w in base["weeks"][:4])


def test_rule_fix_passes_gate_and_audit_row_is_complete():
    db, _ = lakehouse.build(2)
    rules = {**agent.RULES, **agent.PAYOUT_RULE}
    fixed = evals.evaluate(db, rules)
    assert fixed["totals"]["accuracy"] > evals.evaluate(db, agent.RULES)["totals"]["accuracy"]
    assert evals.gate(evals.evaluate(db, agent.RULES), fixed)["pass"]
    r = fixed["runs"][0]
    for f in ("run_id", "agent_version", "input_sha", "decision", "owner", "tools", "latency_ms", "tokens_est", "cost_usd_est"):
        assert f in r
