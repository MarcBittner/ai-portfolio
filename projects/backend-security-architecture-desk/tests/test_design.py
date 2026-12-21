from bsad import design


def test_withdrawal_v2_holds_on_critical_findings():
    r = design.review(design.SAMPLES["withdrawal_v2"]["facts"])
    assert r["verdict"] == "HOLD"
    ids = {f["id"] for f in r["findings"]}
    assert {"threat_model", "authz", "key_custody", "secrets_source", "signing_policy"} <= ids
    assert "Decision: hold." in r["decision"]


def test_indexer_ships_with_one_condition():
    r = design.review(design.SAMPLES["indexer_v2"]["facts"])
    assert r["verdict"] == "SHIP WITH CONDITIONS"
    assert [f["id"] for f in r["findings"]] == ["restore_tested"]
    assert r["checks_skipped"] == 3  # key custody, signing policy and webhook signing do not apply


def test_hardened_webhook_dispatcher_ships():
    r = design.review(design.SAMPLES["webhook_hardened"]["facts"])
    assert r["verdict"] == "SHIP" and r["findings"] == [] and r["score"] == 100
    assert r["decision"].startswith("Decision: ship.")


def test_each_check_fires_on_its_own_mutation():
    base = dict(design.SAMPLES["webhook_hardened"]["facts"])
    mutations = {
        "threat_model": False,
        "caller_auth": "none",
        "authz": "role-only",
        "key_custody": "env-var",
        "signing_policy": ["amount-limits"],
        "rotation_days": 365,
        "field_protection": "disk-only",
        "transport": "plaintext",
        "db_access": "string-built-sql",
        "audit_log": "none",
        "secrets_source": "repo",
        "outbound": "open-internet",
        "webhook_signing": "none",
        "ci_scans": ["sast"],
        "restore_tested": False,
        "logs_redact": False,
    }
    check_by_fact = {c.fact: c.id for c in design.CHECKS}
    assert set(mutations) == set(check_by_fact)
    for fact, bad in mutations.items():
        facts = dict(base)
        facts[fact] = bad
        r = design.review(facts)
        assert check_by_fact[fact] in {f["id"] for f in r["findings"]}, fact


def test_missing_fact_is_a_finding_and_na_is_skipped():
    r = design.review({"threat_model": True})
    assert len(r["findings"]) == len(design.CHECKS) - 1
    r2 = design.review({c.fact: "n/a" for c in design.CHECKS})
    assert r2["findings"] == [] and r2["checks_skipped"] == len(design.CHECKS) and r2["verdict"] == "SHIP"


def test_three_high_findings_hold():
    facts = dict(design.SAMPLES["webhook_hardened"]["facts"])
    facts.update({"rotation_days": 365, "audit_log": "none", "logs_redact": False})
    r = design.review(facts)
    assert r["verdict"] == "HOLD"
    facts["logs_redact"] = True
    r2 = design.review(facts)
    assert r2["verdict"] == "SHIP WITH CONDITIONS"


def test_findings_carry_pattern_and_question():
    r = design.review(design.SAMPLES["withdrawal_v2"]["facts"])
    for f in r["findings"]:
        assert f["pattern"] and f["question"] and " = " in f["read"]
    key = next(f for f in r["findings"] if f["id"] == "key_custody")
    assert "HSM/KMS" in key["pattern"] and "private key" in key["question"]
