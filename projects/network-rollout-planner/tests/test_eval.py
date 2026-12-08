from rollout import diagnose, evaluate


def test_eval_passes_offline_and_is_reproducible():
    a, b = evaluate.run(), evaluate.run()
    assert a == b and a["passed"] and a["exact"] == a["fix_total"]
    assert all(m["tp"] + m["fn"] > 0 for m in a["per_cause"].values())


def test_eval_covers_every_fault_kind_and_every_customer():
    res = evaluate.run()
    assert {c["fault"] for c in res["cases"]} == set(evaluate.FAULTS) | {"as-found"}
    assert {c["customer"] for c in res["cases"]} == {"freightco", "clinicco", "ledgerco"}


def test_eval_fails_when_a_diagnosis_is_broken(monkeypatch):
    real = diagnose.diagnose
    monkeypatch.setattr(diagnose, "diagnose", lambda p, e, r, rows=None: [c for c in real(p, e, r, rows) if c["code"] != "ACL-PORT-MISSING"])
    res = evaluate.run()
    assert not res["passed"] and res["per_cause"]["ACL-PORT-MISSING"]["recall"] == 0


def test_eval_fails_when_a_fix_does_not_hold(monkeypatch):
    monkeypatch.setattr(diagnose, "_apply", lambda *a, **k: [])
    assert not evaluate.run()["passed"]


def test_report_names_the_gate():
    assert "PASS" in evaluate.report(evaluate.run())
