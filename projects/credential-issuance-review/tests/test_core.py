import copy

from credential_review import build, data, diagnose, flow, plan, standards


def rules(r):
    return {v["rule"] for v in r["violations"]}


def test_clean_customers_are_ready():
    for cid in ("motor-vehicles", "licensing-board"):
        r = flow.run(cid)
        assert r["ready"] and r["violations"] == [] and r["credentials_checked"] == 3


def test_broken_customer_findings():
    r = flow.run("workforce-agency")
    assert not r["ready"]
    assert rules(r) == {"map.parse", "meta.https", "offer.tx_code", "vc.pii", "status.present"}
    assert r["records_skipped"] == 2 and r["credentials_checked"] == 2


def test_root_cause_is_date_format_with_evidence():
    r = flow.run("workforce-agency")
    top = r["causes"][0]
    assert top["rule"] == "map.parse" and top["patch"] == {"date_format": "%m/%d/%Y"}
    assert any("log line 2" in e and "05/14/2025" in e for e in top["evidence"])
    assert "2 more record" in top["note"]


def test_fix_exposes_certificate_expiry_then_converges():
    done = flow.converge("workforce-agency")
    assert done["ready"] and len(done["steps"]) == 2
    assert done["steps"][1]["rules"] == ["key.cover"]
    assert done["patches"]["dsc_not_after"] > "2027-12-28"


def test_no_artefact_ready_with_a_finding():
    c = data.customer("workforce-agency", {"date_format": "%m/%d/%Y"})
    b = build.generate(c)
    assert standards.validate_bundle(b)["ready"] is False


def test_infer_date_format():
    recs = data.CUSTOMERS["workforce-agency"]["records"]
    assert build.infer_date_format(recs) == "%m/%d/%Y"
    assert build.infer_date_format([{"issue_date": "01/02/2026"}]) is None


def test_deferred_when_nothing_builds():
    r = flow.run("licensing-board", {"date_format": "%m/%d/%Y"})
    assert r["deferred"] and rules(r) == {"map.parse"}


def test_mdoc_rules():
    c = data.customer("motor-vehicles")
    doc = build.generate(c)["credentials"][0]["credential"]
    assert standards.check_credential(doc) == []
    bad = copy.deepcopy(doc)
    els = bad["issuerSigned"]["nameSpaces"][standards.MDL_NS]
    del els["portrait"]
    els["age_over_21"] = "yes"
    bad["issuerSigned"]["issuerAuth"]["digestAlgorithm"] = "MD5"
    assert {v["rule"] for v in standards.check_credential(bad)} == {
        "mdoc.elements", "mdoc.age_over", "mdoc.digest"}


def test_vc_rules_and_near_misses():
    c = data.customer("licensing-board")
    doc = build.generate(c)["credentials"][0]["credential"]
    assert standards.check_credential(doc) == []
    bad = copy.deepcopy(doc)
    bad["@context"] = ["https://www.w3.org/2018/credentials/v1"]
    bad["type"] = ["ProfessionalLicence"]
    bad["validFrom"], bad["validUntil"] = bad["validUntil"], bad["validFrom"]
    bad["credentialStatus"]["statusListCredential"] = "http://x"
    assert {v["rule"] for v in standards.check_credential(bad)} == {
        "vc.context", "vc.type", "vc.validity", "status.present"}
    near = copy.deepcopy(doc)
    near["proof"]["alg"] = "ES384"
    near["credentialSubject"]["home_city"] = "Springfield"
    assert standards.check_credential(near) == []


def test_offer_must_reference_known_configuration():
    b = build.generate(data.customer("licensing-board"))
    b["offer"]["credential_configuration_ids"] = ["Nope"]
    assert "offer.config_known" in {v["rule"] for v in standards.validate_bundle(b)["violations"]}


def test_plan_has_owners_dates_and_sourced_risks():
    p = plan.build_plan(data.customer("workforce-agency"))
    assert p["untagged"] == [] and p["total_weeks"] == 9
    assert all(w["owner"] and w["start"] < w["end"] for w in p["workstreams"])
    assert all(r["quote"] and r["source"] for r in p["risks"])
    assert p["risks"][0]["level"] == "high"
    assert any("http" in r["quote"] for r in p["risks"])


def test_tagging():
    t = {r["id"]: r["tags"] for r in plan.tag_requirements(
        ["Revoke within an hour.", "Lunch on Friday."])}
    assert t == {"R1": ["status"], "R2": []}
