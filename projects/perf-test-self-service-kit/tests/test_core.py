from ptk import guidance, scriptgen
from ptk.analyze import analyze, knee, robust
from ptk.data import SCENARIOS, build
from ptk.evaluate import run


def test_every_scenario_gets_its_expected_verdict_at_seed_zero():
    for sc, spec in SCENARIOS.items():
        v = analyze(build(sc, 0))["verdict"]
        assert v in ("pass", "inconclusive") if spec["expect"] == "no-fail" else v == spec["expect"], sc


def test_quiet_regression_passes_a_threshold_only_check():
    r = analyze(build("quiet-regression", 0))
    assert r["threshold_only_verdict"] == "pass" and r["verdict"] == "fail"


def test_robust_ignores_one_outlier():
    med, _ = robust([100, 101, 99, 100, 102, 98, 500])
    assert 99 <= med <= 101


def test_headroom_separates_saturation_from_clean():
    assert analyze(build("clean", 0))["headroom"] >= 2
    assert analyze(build("saturation", 0))["headroom"] < 1.25
    assert knee([{"vus": 1, "rps": 1, "p95_ms": 10}, {"vus": 2, "rps": 2, "p95_ms": 11}]) is None


def test_generation_is_deterministic():
    assert build("clean", 3) == build("clean", 3)


def test_parse_and_script_pass_lint():
    p = scriptgen.parse(scriptgen.SAMPLE)
    assert scriptgen.validate(p, scriptgen.SAMPLE) == []
    assert [e["weight"] for e in p["endpoints"]] == [70, 30]
    out = scriptgen.render(p)
    assert all(x["ok"] for x in out["lint"])
    assert "p(95)<200" in out["script"] and "rate<0.005" in out["script"] and "grafana/k6" in out["ci"]


def test_incomplete_description_is_rejected():
    p = scriptgen.parse("Our billing service is slow and we want to test it.")
    errs = scriptgen.validate(p)
    assert any("no endpoints" in e for e in errs) and any("rps missing" in e for e in errs)


def test_model_profile_must_match_description():
    text = "Our x service serves GET /a (100%) at 10 rps for 2 min, p95 under 100 ms, errors under 1%."
    good = '{"endpoints":[{"method":"GET","path":"/a","weight":100}],"rps":10,"duration_min":2,"p95_ms":100,"err_pct":1}'
    bad = good.replace("/a", "/zzz")
    assert scriptgen.from_model_json(good, text) is not None
    assert scriptgen.from_model_json(bad, text) is None
    assert scriptgen.from_model_json("no json", text) is None


def test_guidance_search():
    assert guidance.search("constant arrival rate vs fixed virtual users", 1)[0]["id"] == "PR-1"


def test_eval_gate():
    r = run()
    assert r["gate"]["passed"]
    assert all(c["accuracy"] >= 0.9 for c in r["classes"])
