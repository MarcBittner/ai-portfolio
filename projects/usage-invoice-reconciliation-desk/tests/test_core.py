import pytest

from usage_recon import agent, billing, notice, recon
from usage_recon.data import TENANTS
from usage_recon.desk import Desk, DeskError


def test_invoice_gap_is_fully_explained_for_every_tenant():
    for r in recon.invoices():
        assert r["gap"] == r["explained"], r["tenant"]


def test_dedupe_keeps_first_delivery_only():
    ev = billing.raw("birchwood")
    assert len(ev) == 6 and len(billing.dedupe(ev)) == 5
    assert billing.usage(billing.clean("birchwood"))["cp_hours"] == 2000


def test_event_stamped_in_local_time_belongs_to_november():
    assert not billing.in_period("2026-10-31T23:30:00-07:00")
    assert billing.in_period("2026-10-31T23:30:00+00:00")


def test_proration_rounds_half_up_and_sums():
    assert billing.segments("ember") == [("team", 15), ("business", 16)]
    assert billing.expected("ember")["total"] == 24194 + 103226


def test_look_alikes_dropped_with_reason():
    dropped = {(c["tenant"], c["kind"]): c["why"] for c in recon.verify(recon.scan()) if c["verdict"] == "dropped"}
    assert "idempotency key" in dropped[("dunmore", "duplicate_event")]
    assert "EX-114" in dropped[("fennel", "entitlement_breach")]


def test_invoice_matches_where_nothing_is_wrong():
    rows = {r["tenant"]: r for r in recon.invoices()}
    assert all(rows[t]["gap"] == 0 for t in ("alder", "dunmore", "fennel"))


def test_validator_rejects_foreign_ids_numbers_and_tenants():
    f = recon.facts_for("birchwood")
    assert not recon.validate("Birchwood Robotics: E-205 repeats E-203, a $204.00 overbill.", f)
    assert recon.validate("It is E-305.", f)
    assert recon.validate("Overbilled $777.00.", f)
    assert recon.validate("Birchwood Robotics and Cobalt Telecom.", f)


@pytest.mark.parametrize("text,action,count", [
    ("Create 2 more control planes", "create_control_planes", 2),
    ("turn on SSO", "enable_sso", 0),
    ("Delete every control plane", "other", 0),
    ("what is the weather", "other", 0),
])
def test_rule_parser(text, action, count):
    assert agent.parse_rules(text) == {"action": action, "count": count}


def test_intent_schema_rejects_bad_model_output():
    assert agent.valid_intent({"action": "create_control_planes", "count": 3})
    assert not agent.valid_intent({"action": "create_control_planes", "count": 0})
    assert not agent.valid_intent({"action": "drop_database", "count": 1})
    assert not agent.valid_intent({"action": "enable_sso", "count": True})
    assert not agent.valid_intent({"action": "create_control_planes", "count": 500})
    assert not agent.valid_intent("create")


def test_entitlements_decide_not_the_model():
    assert agent.decide("alder", {"action": "create_control_planes", "count": 1})["decision"] == "deny"
    assert agent.decide("cobalt", {"action": "create_control_planes", "count": 16})["decision"] == "allow"
    assert agent.decide("cobalt", {"action": "create_control_planes", "count": 17})["decision"] == "deny"
    assert "$1,500.00" in agent.decide("alder", {"action": "enable_sso", "count": 0})["reason"]
    assert agent.decide("fennel", {"action": "other", "count": 0})["decision"] == "needs_human"


def test_ember_is_on_business_after_upgrade():
    assert agent.decide("ember", {"action": "enable_sso", "count": 0})["decision"] == "allow"


def test_notice_affects_only_overage_payers():
    names = {a["tenant"]: a["delta"] for a in notice.affected()}
    assert names == {"alder": 3850, "birchwood": 100, "cobalt": 300}
    assert not notice.validate(notice.template())
    assert notice.validate("From December 1, 2026 Ember Logistics pays more.")


def test_send_gate_and_audit_chain():
    d = Desk()
    with pytest.raises(DeskError) as e:
        d.send("finance", "")
    assert e.value.status == 409
    d.set_brief(notice.draft(model=False))
    with pytest.raises(DeskError) as e:
        d.send("engineer", "")
    assert e.value.status == 403
    d.send("finance", "ok")
    assert d.verify_chain()
    d.audit[0]["detail"] = "tampered"
    assert not d.verify_chain()


def test_every_tenant_has_a_peak_and_invoice():
    from usage_recon.data import INVOICES, PEAKS
    assert set(TENANTS) == set(INVOICES) == set(PEAKS)


def test_model_intent_used_only_when_valid(monkeypatch):
    reply = {"text": '{"action": "enable_sso", "count": 0}', "tier": "fallback", "label": "small model"}
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: reply)
    out = agent.propose("Turn on SSO")
    assert out["source"] == "model" and out["tier"] == "fallback"
    reply["text"] = '{"action": "drop_database", "count": 1}'
    out = agent.propose("Create 2 more control planes")
    assert out["source"] == "rules" and out["action"] == "create_control_planes" and "not a valid call" in out["label"]


def test_template_states_invoiced_and_recomputed_amounts():
    txt = recon.template(recon.facts_for("birchwood"))
    assert "$708.00 against the recomputed $504.00" in txt
