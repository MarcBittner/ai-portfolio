from fde_tracker.data import CUSTOMERS
from fde_tracker.diagnose import diagnose
from fde_tracker.drift import detect
from fde_tracker.extract import extract_rules, grounded
from fde_tracker.integrate import build_artifact, discover_mapping, validate
from fde_tracker.plan import build_plan
from fde_tracker.playbook import gaps, mine


def test_items_are_grounded_in_the_notes():
    for c in CUSTOMERS.values():
        for it in extract_rules(c["notes"]):
            assert grounded(it, c["notes"])
    assert not grounded({"source": "N1", "quote": "invented"}, CUSTOMERS["alder"]["notes"])


def test_owner_follows_who_is_asked():
    ask = [i for i in extract_rules(CUSTOMERS["alder"]["notes"]) if i["due"] == "2026-11-20"][0]
    assert ask["owner"] == "FDE" and ask["kind"] == "commitment"


def test_risks_carry_sources_and_blockers_are_high():
    plan = build_plan(CUSTOMERS["brightwave"])
    assert all(r["sources"] for r in plan["risks"])
    assert any(r["severity"] == "high" and r["tag"] == "security_review" for r in plan["risks"])


def test_mapping_handles_three_payload_shapes():
    assert discover_mapping(CUSTOMERS["alder"]["samples"])["text"] == "body"
    assert discover_mapping(CUSTOMERS["brightwave"]["samples"])["text"] == "ticket.description"
    assert discover_mapping(CUSTOMERS["cinder"]["samples"])["email"] == "contact.email"


def test_clean_customer_ready_broken_customer_blocked():
    a = CUSTOMERS["alder"]
    assert validate(a, build_artifact(a))["ready"]
    c = CUSTOMERS["cinder"]
    res = validate(c, build_artifact(c))
    assert not res["ready"] and [f["check"] for f in res["failing"]] == ["recorded deliveries succeed"]


def test_residency_sets_region_and_masking():
    art = build_artifact(CUSTOMERS["brightwave"])
    assert art["region"] == "eu-west-1" and art["mask"] == ["requester.email"]


def test_broken_customer_diagnosed_with_the_matching_note():
    c = CUSTOMERS["cinder"]
    res = diagnose("\n".join(c["logs"]["webhook"]), c["notes"])
    assert res["cause"] == "secret_rotation" and res["failures"] == 8
    assert res["note"]["id"] == "C4" and res["note"]["first_failure"] == "2026-11-21"


def test_diagnosis_abstains_without_a_signature():
    assert diagnose("collector poll timeout")["cause"] == "inconclusive"
    assert diagnose("")["cause"] == "inconclusive"


def test_drift_finds_what_changed_for_brightwave_only():
    kinds = {(d["type"], d["detail"][:12]) for d in detect(CUSTOMERS["brightwave"])}
    assert ("scope", "'sla' was ra") in kinds and any(t == "overdue" for t, _ in kinds)
    assert any("region deployed us-east-1" in d["detail"] for d in detect(CUSTOMERS["brightwave"]))
    assert detect(CUSTOMERS["alder"]) == []


def test_playbooks_need_two_customers_and_gaps_are_unasked_questions():
    pb = {e["tag"] for e in mine()["playbooks"]}
    assert pb == {"sso", "ip_allowlist", "rate_limit", "pii"}
    assert [g["tag"] for g in gaps("cinder")] == ["sso"]
