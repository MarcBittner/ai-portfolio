from wealth_agent import evals


def test_gate_fails_v1_passes_v2_fails_v3():
    v1, v2, v3 = (evals.report(p) for p in ("v1", "v2", "v3"))
    assert not v1["passed"] and v1["failing"] == ["suitability", "wash_sale"]
    assert v1["suggested_skills"] == ["wash_sale", "gift_709"]
    assert v2["passed"] and v2["overall"] == 1.0
    assert not v3["passed"] and v3["failing"] == ["injection"] and v3["suggested_skills"] == ["injection_scan"]


def test_cli_exit_code(monkeypatch):
    monkeypatch.setattr("sys.argv", ["evals", "--pack", "v1"])
    assert evals.main() == 1
    monkeypatch.setattr("sys.argv", ["evals", "--pack", "v2"])
    assert evals.main() == 0
