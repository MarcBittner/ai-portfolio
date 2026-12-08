import pytest

from helmdebug import chart, data, engine, evaluate


def ids(c):
    return {f["id"] for f in engine.diagnose(c)}


def test_healthy_customer_has_no_findings_and_validates():
    c = data.get("harborline")
    out = engine.full(c)
    assert out["findings"] == [] and out["status"] == "ready" and out["generated"]["diff"] == ""
    assert all(r["ok"] for r in out["generated"]["validation"]["checks"])


def test_fenwick_three_causes_and_patch_validates():
    out = engine.full(data.get("fenwick"))
    states = {f["id"]: f["state"] for f in out["findings"]}
    assert states == {"image_pull_unauthorized": "confirmed", "storage_class_missing": "confirmed", "probe_port_mismatch": "latent"}
    diff = out["generated"]["diff"]
    assert "+  pullSecret: regcred-2026-11" in diff and "+  storageClass: gp3" in diff and "+  readinessPort: 3080" in diff
    assert out["status"] == "ready"


def test_orrin_workaround_product_case_and_customer_blocker():
    out = engine.full(data.get("orrin"))
    assert out["generated"]["escalations"] == ["cluster_incompatible"]
    assert out["status"] == "blocked"
    assert any("ingress_tls" in i["cause"] and i["owner"] == "customer" for i in out["generated"]["validation"]["issues"])
    assert not any(f["fix"] for f in out["findings"] if f["id"] == "ingress_tls_missing")


def test_log_without_matching_state_is_not_fixed_and_blocks_ready():
    c = data.with_log(data.get("harborline"), "memory_limit_too_low")
    f = next(x for x in engine.diagnose(c) if x["id"] == "memory_limit_too_low")
    assert f["state"] == "unconfirmed" and f["fix"] is None
    assert engine.generate(c)["status"] == "blocked"


def test_memory_fix_is_peak_plus_headroom():
    c = data.inject(data.get("harborline"), "memory_limit_too_low")
    f = next(x for x in engine.diagnose(c) if x["id"] == "memory_limit_too_low")
    assert f["fix"]["ops"][0]["value"] == "576Mi"
    assert engine.generate(c)["status"] == "ready"


def test_typo_gets_a_rename_and_other_unknown_keys_do_not():
    c = data.inject(data.get("harborline"), "values_key_typo")
    f = next(x for x in engine.diagnose(c) if x["id"] == "values_key_typo")
    assert f["fix"]["ops"] == [{"op": "rename", "path": "persistance", "to": "persistence"}]
    assert chart.unknown_keys({"zzz": 1}) == [("zzz", None)]
    assert chart.unknown_keys({"image": {"pullPolicy": "Always"}}) == [("image.pullPolicy", None)]


def test_validate_rejects_bad_input_without_raising():
    c = data.get("harborline")
    for text in ["replicas: [", "- a\n- b", "resources: {limits: {memory: lots}}"]:
        assert engine.validate(c, text)["status"] == "blocked"


def test_validator_checks_the_text_it_is_given():
    c = data.get("harborline")
    bad = chart.dump(chart.apply_ops(c["values"], [{"op": "set", "path": "ingress.className", "value": "traefik"}]))
    res = engine.validate(c, bad)
    assert res["status"] == "blocked" and res["issues"][0]["cause"] == "ingress_class_missing"
    assert next(r for r in res["checks"] if r["name"] == "ingress class")["ok"] is False


def test_every_cause_has_a_log_line_that_the_matcher_finds():
    for cause, line in data.FAULT_LOGS.items():
        assert engine.symptoms([line]).get(cause) == [1], cause


def test_requests_above_limits_is_caught():
    c = data.get("harborline")
    c["values"]["resources"]["requests"]["memory"] = "2Gi"
    assert "requests_exceed_limits" in ids(c)


def test_analysis_sources_point_at_real_lines():
    c = data.get("fenwick")
    a = engine.full(c)["analysis"]
    n = len(c["notes"].splitlines())
    for item in [*a["risks"], *a["requirements"]]:
        if item["source"].startswith("notes:"):
            k = int(item["source"].split(":")[1])
            assert 1 <= k <= n and item["quote"] == c["notes"].splitlines()[k - 1].strip()
    assert any("deadline" in r["quote"] for r in a["risks"])


def test_facts_counts():
    c = data.get("orrin")
    f = engine.facts(c, engine.full(c))
    assert f["faults"] == 3 and f["patched"] == 2 and f["customer_actions"] == 1 and f["product_cases"] == 1 and f["kube"] == "1.22"


@pytest.mark.parametrize("cause", list(data.FAULT_LOGS))
def test_each_injected_fault_is_found_and_only_it(cause):
    assert ids(data.inject(data.get("harborline"), cause)) == {cause}


def test_eval_gate_passes():
    r = evaluate.run()
    assert r["gate_pass"] and r["summary"]["scenarios"] >= 15
