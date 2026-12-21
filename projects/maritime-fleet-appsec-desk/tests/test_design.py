from mfad import data, design


def good_facts():
    return dict(data.DESIGN_SAMPLES["voyage_plan_hardened"]["facts"])


def ids(review):
    return {f["id"] for f in review["findings"]}


def test_samples_verdicts():
    assert design.review(data.DESIGN_SAMPLES["command_edge_v2"]["facts"])["verdict"] == "HOLD"
    assert design.review(data.DESIGN_SAMPLES["telemetry_v2"]["facts"])["verdict"] == "SHIP WITH CONDITIONS"
    assert design.review(data.DESIGN_SAMPLES["voyage_plan_hardened"]["facts"])["verdict"] == "SHIP"


def test_hardened_design_has_no_findings_and_scores_zero():
    r = design.review(good_facts())
    assert r["findings"] == [] and r["score"] == 0 and r["verdict"] == "SHIP"


def test_empty_facts_holds():
    r = design.review({})
    assert r["verdict"] == "HOLD" and any(f["id"] == "threat_model" for f in r["findings"])


def test_one_high_is_conditions_three_high_holds():
    facts = good_facts()
    facts["input_validation"] = "none"
    r = design.review(facts)
    assert r["verdict"] == "SHIP WITH CONDITIONS" and ids(r) == {"input_validation"}
    facts["field_protection"] = "plaintext"
    facts["transport"] = "plaintext"
    r = design.review(facts)
    assert r["verdict"] == "HOLD" and len([f for f in r["findings"] if f["severity"] == "high"]) == 3


def test_one_critical_holds():
    facts = good_facts()
    facts["object_authz"] = "role-only"
    r = design.review(facts)
    assert r["verdict"] == "HOLD" and ids(r) == {"object_authz"}
    assert r["findings"][0]["read"] == "object_authz: role-only"
    assert r["findings"][0]["question"]


def test_na_facts_are_skipped_not_failed():
    facts = good_facts()
    facts["command_signing"] = "n/a"
    facts["update_signing"] = "n/a"
    facts["audit_log"] = "n/a"
    r = design.review(facts)
    assert r["verdict"] == "SHIP"
    assert {"command_signing", "update_signing", "audit_log"} <= set(r["skipped"])


MUTATIONS = [
    ("threat_model", "stale", "critical"),
    ("auth", "shared-key", "critical"),
    ("object_authz", "role-only", "critical"),
    ("command_signing", "sig-only", "critical"),
    ("secrets_source", "env", "critical"),
    ("input_validation", "none", "high"),
    ("field_protection", "plaintext", "high"),
    ("transport", "plaintext", "high"),
    ("token_validation", "alg-any", "high"),
    ("audit_log", "none", "high"),
    ("ci_scans", ["sast"], "high"),
    ("update_signing", False, "high"),
    ("egress_allowlist", False, "medium"),
    ("rate_limit", False, "medium"),
    ("dependency_pinning", False, "medium"),
    ("log_redaction", False, "medium"),
    ("debug_endpoints", True, "medium"),
    ("default_creds", True, "high"),
]


def test_each_check_fires_on_its_own_mutation():
    facts = good_facts()
    for fact, value, severity in MUTATIONS:
        if fact == "ci_scans":
            base = dict(facts)
            base.pop("ci_scans", None)
            base["ci_scans"] = value
            mutated = base
        elif fact == "default_creds":
            mutated = {**facts, fact: value, "threat_model": "updated"}
        else:
            mutated = {**facts, fact: value}
        r = design.review(mutated)
        hit = [f for f in r["findings"] if f["fact"] == fact]
        assert hit, f"{fact} mutation did not fire"
        assert hit[0]["severity"] == severity


def test_findings_sorted_by_severity():
    facts = good_facts()
    facts["log_redaction"] = False
    facts["auth"] = "none"
    r = design.review(facts)
    assert [f["severity"] for f in r["findings"]] == ["critical", "medium"]
