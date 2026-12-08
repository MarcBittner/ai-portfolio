import pytest

from fleet_controls import identity
from fleet_controls.audit import AuditLog


def _log():
    log = AuditLog()
    for i in range(4):
        log.append("agent_action", "dana", decision="allow", kind="command", value=f"ls {i}", rules=[])
    return log


def test_chain_verifies_and_detects_edit_at_exact_entry():
    log = _log()
    assert log.verify() == {"ok": True, "entries": 4, "first_bad": None}
    log.tamper(2)
    assert log.verify()["first_bad"] == 2


def test_deleting_an_entry_breaks_the_chain():
    log = _log()
    del log.entries[1]
    assert not log.verify()["ok"]


def test_exports():
    log = _log()
    assert len(log.jsonl().splitlines()) == 4
    assert log.cef().startswith("CEF:0|")


def test_sso_maps_group_to_role():
    p = identity.verify_assertion(identity.issue_assertion("dana.ortiz@contractors.example"))
    assert p.role == "contractor" and p.mapped == ("ext-contractors",)


def test_forged_groups_fail_signature():
    t = identity.forge_groups(identity.issue_assertion("dana.ortiz@contractors.example"), ["it-admins"])
    with pytest.raises(identity.AuthError, match="signature"):
        identity.verify_assertion(t)


def test_expired_unmapped_and_deprovisioned_are_refused():
    with pytest.raises(identity.AuthError, match="expired"):
        identity.verify_assertion(identity.issue_assertion("priya.nair@acme.example", now=1000))
    with pytest.raises(identity.AuthError, match="no asserted group"):
        identity.verify_assertion(identity.issue_assertion("tom.reyes@acme.example"))
    with pytest.raises(identity.AuthError, match="deprovisioned"):
        identity.verify_assertion(identity.issue_assertion("jo.kim@acme.example"))


def test_alg_none_is_rejected():
    import base64
    import json
    t = identity.issue_assertion("sam.okafor@acme.example")
    head = base64.urlsafe_b64encode(json.dumps({"alg": "none"}).encode()).rstrip(b"=").decode()
    with pytest.raises(identity.AuthError, match="algorithm"):
        identity.verify_assertion(head + "." + t.split(".")[1] + ".")


def test_multiple_groups_resolve_to_most_restrictive_role():
    assert identity.role_for(["it-admins", "ext-contractors"])[0] == "contractor"
