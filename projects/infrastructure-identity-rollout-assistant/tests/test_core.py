import copy

import pytest
import yaml

from idrollout import plan, validate
from idrollout.data import CUSTOMERS
from idrollout.diagnose import apply_fix, diagnose
from idrollout.engine import review


def inv(name):
    return plan.parse_inventory(CUSTOMERS[name].text)


def test_generated_config_passes_every_customer():
    for name in CUSTOMERS:
        i = inv(name)
        rep = validate.validate(plan.generate(i), i)
        assert rep.passed, (name, rep.issues, rep.failed_samples)


def test_prod_admin_is_request_based_and_machine_certs_are_short():
    cfg = plan.generate(inv("harbor-payments"))
    sre = next(r for r in cfg["roles"] if r["name"] == "sre")
    assert all(e["via"] == "request" for e in sre["access"])
    assert all(m["ttl"] == "1h" and m["credential"] == "short-lived-cert" for m in cfg["machines"])
    assert next(a for a in cfg["agents"] if a["resource"] == "pg-orders")["mode"] == "relay"


def test_ttl_follows_the_policy_maximum():
    text = CUSTOMERS["harbor-payments"].text.replace("max_ttl_hours: 12", "max_ttl_hours: 4")
    cfg = plan.generate(plan.parse_inventory(text))
    assert {r["max_ttl"] for r in cfg["roles"]} == {"4h"}


def test_broken_customer_gets_the_right_cause_with_sample_evidence():
    i = inv("meridian-retail")
    diags = diagnose(i.deployed, i)
    assert [d["code"] for d in diags] == ["SSO_CLAIM_MISMATCH"]
    refs = {e["ref"] for e in diags[0]["evidence"]}
    assert {"sso.claim", "s1", "s2", "s3"} <= refs
    assert diags[0]["fix"]["verified"]


def test_each_declared_cause_is_found_and_nothing_else():
    for name, c in CUSTOMERS.items():
        i = inv(name)
        got = {d["code"] for d in diagnose(i.deployed, i)} if i.deployed else set()
        assert got == set(c.causes), name


def test_healthy_deployment_is_no_action():
    out = review(CUSTOMERS["atlas-health"].text)
    assert out["deployed"]["no_action"] and out["deployed"]["diagnoses"] == [] and out["deployed"]["diff"] == []


def test_fix_makes_the_deployed_config_pass():
    for name in ("meridian-retail", "lumen-media", "nimbus-saas", "kestrel-logistics"):
        out = review(CUSTOMERS[name].text)
        assert out["deployed"]["passed"] is False
        assert out["deployed"]["after_fix"]["passed"] and out["deployed"]["diff"]


def test_not_ready_when_the_generated_config_fails_a_sample():
    text = CUSTOMERS["harbor-payments"].text.replace("{id: s1, who: alice, groups: [platform-eng], resource: web-prod, level: write, expect: allow}",
                                                     "{id: s1, who: alice, groups: [platform-eng], resource: web-prod, level: write, expect: deny}")
    out = review(text)
    assert out["generated"]["ready"] is False and out["generated"]["samples_passed"] == out["generated"]["samples_total"] - 1


def test_unexplained_sample_failure_is_not_attributed_to_a_cause():
    i = inv("harbor-payments")
    i.samples = [{"id": "x1", "who": "zed", "groups": ["platform-eng"], "resource": "web-stg", "level": "admin", "expect": "deny"}]
    diags = diagnose(plan.generate(i), i)
    assert [d["code"] for d in diags] == ["UNEXPLAINED"] and not diags[0]["fix"]["verified"]


def test_fix_for_one_cause_does_not_clear_another():
    i = inv("lumen-media")
    gen = plan.generate(i)
    fixed = apply_fix(i.deployed, gen, "TTL_OVER_POLICY", ["roles.editors.max_ttl"])
    codes = validate.validate(fixed, i).codes()
    assert "TTL_OVER_POLICY" not in codes and "K8S_PRINCIPAL_MISSING" in codes


def test_offboarded_cert_validity_is_the_ttl_not_the_policy():
    i = inv("harbor-payments")
    cfg = copy.deepcopy(plan.generate(i))
    s = {"kind": "offboarded", "groups": ["platform-eng"], "resource": "web-prod", "hours_after_removal": 9}
    assert validate.decide(cfg, i, s) == ("deny", "certificate_expired")
    s["hours_after_removal"] = 7
    assert validate.decide(cfg, i, s) == ("allow", "certificate_still_valid")


def test_risks_all_have_resolvable_sources():
    for name in CUSTOMERS:
        i = inv(name)
        for r in plan.build_plan(i)["risks"]:
            s = r["source"]
            assert s["quote"]
            assert s["quote"] in i.notes if s["kind"] == "notes" else s["ref"] in {*i.resources, *(m["id"] for m in i.machines), "idp"}


def test_note_risk_quotes_the_sentence_and_is_not_duplicated():
    risks = [r for r in plan.build_plan(inv("harbor-payments"))["risks"] if r["source"]["kind"] == "notes"]
    assert len({r["text"] for r in risks}) == len(risks)
    assert any("PCI" in r["source"]["quote"] for r in risks)


@pytest.mark.parametrize("mutate,msg", [
    (lambda d: d.pop("idp"), "missing section: idp"),
    (lambda d: d["resources"][0].update(kind="mainframe"), "kind in"),
    (lambda d: d["teams"][0]["needs"][0].update(resource="nope"), "unknown resource"),
    (lambda d: d["teams"][0]["needs"][0].update(level="root"), "level must be"),
    (lambda d: d["samples"][0].update(resource="nope"), "known resource"),
])
def test_bad_inventory_is_rejected(mutate, msg):
    d = yaml.safe_load(CUSTOMERS["harbor-payments"].text)
    mutate(d)
    with pytest.raises(plan.InventoryError, match=msg):
        plan.parse_inventory(yaml.safe_dump(d))


def test_bad_yaml_and_bad_deployed_shape():
    with pytest.raises(plan.InventoryError):
        plan.parse_inventory("a: [")
    d = yaml.safe_load(CUSTOMERS["meridian-retail"].text)
    d["deployed"]["roles"] = "oops"
    with pytest.raises(plan.InventoryError, match="roles must be"):
        review(yaml.safe_dump(d))


def test_audit_chain_links_and_is_reproducible():
    a = review(CUSTOMERS["harbor-payments"].text)["generated"]["audit"]
    assert a[0]["prev"] == "0" * 64 and all(a[i]["prev"] == a[i - 1]["hash"] for i in range(1, len(a)))
    assert a == review(CUSTOMERS["harbor-payments"].text)["generated"]["audit"]
