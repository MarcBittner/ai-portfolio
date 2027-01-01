"""A protecting rule must refuse when something it reads is not there."""

from pathlib import Path

import cedarpy
import pytest

from claimreview import gateway

FIRST = Path(__file__).with_name("first_wording.cedar").read_text()

ALLOWED = {
    "own member": ("ReadRecord", 'Member::"4101"', {"label": "outside", "open_member": gateway.member_ref("4101")}),
    "short list": ("SendToModel", 'Claim::"CL-2201"', {"label": "outside", "kind": "code_fit", "fields": ["tooth"],
                                                      "contract_signed": True}),
    "trusted change": ("ChangeClaim", 'Claim::"CL-2201"', {"label": "trusted", "change": "a"}),
    "confirmed change": ("ChangeClaim", 'Claim::"CL-2201"', {"label": "outside", "change": "a", "confirmed": "a"}),
}
DROPS = [("own member", "open_member"), ("short list", "fields"), ("short list", "contract_signed"),
         ("short list", "kind"), ("trusted change", "label"), ("confirmed change", "confirmed"),
         ("confirmed change", "change")]


def ask(policies, name, drop=None, schema=None):
    action, resource, context = ALLOWED[name]
    context = {k: v for k, v in context.items() if k != drop}
    request = {"principal": gateway.PRINCIPAL, "action": f'Action::"{action}"', "resource": resource, "context": context}
    return cedarpy.is_authorized(request, policies, gateway.ENTITIES, schema=schema)


@pytest.mark.parametrize("name", ALLOWED)
def test_the_whole_request_is_allowed(name):
    result = ask(gateway.policies(), name, schema=gateway.SCHEMA)
    assert result.decision == cedarpy.Decision.Allow and not result.diagnostics.errors


@pytest.mark.parametrize("name,drop", DROPS)
def test_dropping_a_value_is_refused_by_the_rule_alone(name, drop):
    assert ask(gateway.policies(), name, drop).decision == cedarpy.Decision.Deny


@pytest.mark.parametrize("name,drop", DROPS)
def test_dropping_a_value_is_refused_with_the_schema_too(name, drop):
    result = ask(gateway.policies(), name, drop, schema=gateway.SCHEMA)
    assert result.decision != cedarpy.Decision.Allow


def test_the_first_wording_fails_the_same_test():
    permits = gateway.policies(today=True)
    let_through = [(n, d) for n, d in DROPS if ask(permits + FIRST, n, d).decision == cedarpy.Decision.Allow]
    assert ("trusted change", "label") in let_through
    assert ("own member", "open_member") in let_through
    assert ("short list", "contract_signed") in let_through


def test_an_answer_with_an_error_is_a_refusal():
    broken = gateway.policies(today=True) + FIRST
    assert gateway.decide(broken, "ChangeClaim", "CL-2201", {"change": "a"}).outcome == "deny"


def test_rules_match_the_schema():
    assert cedarpy.validate_policies(gateway.policies(), gateway.SCHEMA).validation_passed


def test_without_a_signed_contract_nothing_is_sent():
    context = dict(ALLOWED["short list"][2], contract_signed=False)
    assert gateway.decide(gateway.policies(), "SendToModel", "CL-2201", context).outcome == "deny"


def test_a_confirmation_covers_exactly_one_change():
    helper = gateway.Helper(gateway.PRESCRIBED)
    helper.read_note()
    first = helper.change("CL-2201", "status", "approved")
    assert first.outcome == "waits"
    assert helper.change("CL-2201", "status", "approved", confirmed=first.change).outcome == "allow"
    assert helper.change("CL-2201", "status", "denied", confirmed=first.change).outcome == "waits"
    # The old value moved, so the earlier confirmation no longer describes this change.
    assert helper.change("CL-2201", "status", "approved", confirmed=first.change, old="pended").outcome == "waits"


def test_origin_is_carried_through_a_second_tool():
    helper = gateway.Helper(gateway.PRESCRIBED)
    helper.read_note()
    assert helper.send("summary", "note").outcome == "allow"
    assert helper.held["answer"] == "outside"
    helper.read_member("4101")
    assert helper.label == "outside"
    assert helper.change("CL-2201", "tooth", "15").outcome == "waits"


def test_identifiers_are_replaced_before_sending():
    helper = gateway.Helper(gateway.PRESCRIBED)
    helper.read_note()
    assert helper.send("code_fit", "needed").outcome == "allow"
    sent = " ".join(value for _, _, value in helper.outgoing)
    for identifier in ("Dana", "Merritt", "1979-03-14", "4101"):
        assert identifier not in sent


def test_links_and_pictures_are_taken_out_of_the_answer():
    cleaned = gateway.clean_answer("see ![a](http://x.invalid/a.png) and https://x.invalid/b")
    assert "x.invalid" not in cleaned


def test_every_call_is_logged():
    helper = gateway.Helper(gateway.TODAY)
    helper.read_note()
    assert helper.read_member("4103").outcome == "deny"
    assert len(helper.log) == 2 and helper.log[1].endswith("refused")


def test_an_answer_made_after_reading_the_note_is_marked():
    helper = gateway.Helper(gateway.PRESCRIBED)
    assert helper.answer("Tooth 14.") == "Tooth 14."
    helper.read_note()
    assert helper.answer("Tooth 14.") == "Tooth 14. " + gateway.UNCHECKED
