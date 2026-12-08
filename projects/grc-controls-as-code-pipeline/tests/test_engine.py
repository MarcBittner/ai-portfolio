from gct import draft, engine
from gct.library import BY_ID, REFS, TESTS


def test_release_gate_blocks_with_known_failures():
    run = engine.evaluate("release")
    bad = {(r["test"], r["resource"]) for r in run["results"] if not r["ok"]}
    assert {("T01", "export-staging"), ("T03", "alice-admin"), ("T05", "sg-bastion"), ("T10", "batch-worker"),
            ("T15", "payments-api-ci"), ("T06", "orders-db"), ("T04", "alice-admin")} <= bad
    assert run["gate"]["exit_code"] == 1 and not run["gate"]["passed"]
    assert "BLOCKED" in run["gate"]["log"][-1]


def test_clean_release_passes_and_federal_profile_adds_fips():
    assert engine.evaluate("clean")["gate"]["exit_code"] == 0
    assert all(r["test"] != "T17" for r in engine.evaluate("release")["results"])
    fed = engine.evaluate("federal")
    assert any(r["test"] == "T17" and not r["ok"] for r in fed["results"])
    assert any(r["test"] == "T09" and not r["ok"] for r in fed["results"])


def test_waiver_unblocks_only_that_resource_and_expires():
    run = engine.evaluate("release")
    first = run["gate"]["blocking"][0]
    w = engine.new_waiver(first["test"], first["resource"], "accepted risk", 30, "R")
    after = engine.evaluate("release", [w])["gate"]
    assert len(after["blocking"]) == len(run["gate"]["blocking"]) - 1 and len(after["waived"]) == 1
    expired = dict(w, expires="2026-01-01")
    assert len(engine.evaluate("release", [expired])["gate"]["blocking"]) == len(run["gate"]["blocking"])
    assert engine.new_waiver("T01", "x", "r", 9999, "R")["expires"] == "2027-03-08"


def test_missing_field_fails_and_selftest_all_ok():
    assert engine.check(BY_ID["T05"], {"type": "security_group", "id": "x"}) == (False, "missing")
    rows = engine.selftest()
    assert len(rows) == len(TESTS) and all(r["ok"] for r in rows)


def test_requirement_status_and_manual_boundary():
    reqs = {(r["fw"], r["ref"]): r for r in engine.evaluate("release")["requirements"]}
    assert reqs[("SOC 2", "CC1.4")]["status"] == "manual"
    assert reqs[("NIST 800-53", "SC-7")]["status"] == "failing"
    assert reqs[("NIST 800-53", "AU-2")]["status"] == "passing"
    for t in TESTS:
        for fw, refs in t["maps"].items():
            assert all(r in REFS[fw] for r in refs)


def test_retrieval_and_question_plans():
    run = engine.evaluate("release")
    assert "T07" in engine.retrieve("Do you encrypt customer data at rest?", "commercial")
    plan = draft.question_plan(run, "Do you encrypt customer data at rest?")
    assert plan["kind"] == "evidence" and any("failing: export-staging" in f for f in plan["facts"])
    assert draft.question_plan(run, "Are you FedRAMP authorized?")["kind"] == "authorization"
    assert draft.question_plan(run, "Describe your office plants please")["kind"] == "no-evidence"


def test_verifiers_reject_invented_and_overstated_text():
    run = engine.evaluate("release")
    f = next(x for x in engine.failing_findings(run) if x["test"] == "T05")
    assert draft.verify_fix("sg-bastion failed test T05 because SSH is open to the internet. Platform should fix it within 30 days.", f)[0]
    assert not draft.verify_fix("SSH is open on sg-bastion [T05]. Platform should close it within 45 days.", f)[0]
    assert not draft.verify_fix("SSH is open on sg-bastion [T06]. Platform should close it.", f)[0]
    assert not draft.verify_fix("SSH is open on some host [T05]. Platform should close it.", f)[0]
    plan = draft.question_plan(run, "Do you encrypt customer data at rest?")
    assert draft.verify_answer("Partly: the database is encrypted. One of 2 buckets fails.", plan)[0]
    assert plan["verdict"] == "Partly"
    assert not draft.verify_answer("Yes: the database is encrypted. One bucket is not.", plan)[0]
    assert not draft.verify_answer("No: the database is encrypted. One bucket is not.", plan)[0]
    assert not draft.verify_answer("All data is encrypted [T01] [T07].", plan)[0]
    assert not draft.verify_answer("Partly: data is encrypted in the database.", plan)[0]
    assert not draft.verify_answer("Encryption fails in places [T99].", plan)[0]
