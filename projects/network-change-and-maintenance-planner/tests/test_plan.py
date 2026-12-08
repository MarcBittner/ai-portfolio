import pytest

from netchange import change as ch
from netchange import plan as pl


@pytest.mark.parametrize("c", ch.SEEDED, ids=lambda c: c["id"])
def test_rollback_restores_the_starting_state(c):
    assert pl.roundtrip_ok(ch.validate(c))


def test_forward_plan_ends_back_in_service_with_the_new_image():
    c = ch.validate({"kind": "upgrade_nos", "targets": ["spine1"], "start": "03:30"})
    ops = pl.operations(c)
    end = pl.apply(pl.base_state(c), ops)
    assert end[("spine1", "image")] != pl.base_state(c)[("spine1", "image")]
    assert end[("spine1", "overload")] == "off" and all(v == "up" for (d, k), v in end.items() if k.startswith("if:"))


def test_each_vendor_gets_its_own_syntax():
    out = {}
    for dev in ("spine1", "spine2", "spine3", "spine4"):
        out[dev] = "\n".join(x for o in pl.device_ops(dev, "upgrade_nos") for x in pl.render(o))
    assert "interface Ethernet1\n   shutdown" in out["spine1"] and "install source flash:" in out["spine1"]
    assert "set interfaces et-0/0/1 disable" in out["spine2"] and "request system software add" in out["spine2"]
    assert "interface Ethernet1/1\n  shutdown" in out["spine3"] and "install all nxos" in out["spine3"]
    assert "config interface shutdown Ethernet8" in out["spine4"] and "sonic-installer install" in out["spine4"]


def test_playbook_uses_vendor_modules_and_has_checks():
    b = pl.build({"kind": "upgrade_nos", "targets": ["spine2"], "start": "03:30"})
    assert "junipernetworks.junos.junos_config" in b["playbook"] and "serial: 1" in b["playbook"] and "pre-check spine2" in b["playbook"]
    assert "rollback" in b["rollback_playbook"] and b["git"]["branch"].startswith("change/cr-custom-")


def test_rejected_change_still_gets_a_plan_but_merge_is_blocked():
    b = pl.build({"id": "CR-102", "kind": "upgrade_nos", "targets": ["spine1"], "start": "14:00"})
    assert b["assessment"]["verdict"] == ch.REJECT and not b["merge_allowed"]
    assert next(g for g in b["gates"] if g["name"] == "blast-radius")["ok"] is False


def test_approved_change_passes_every_gate():
    b = pl.build({"id": "CR-101", "kind": "replace_optic", "targets": ["leaf1-spine2"], "start": "14:00"})
    assert b["merge_allowed"] and all(g["ok"] for g in b["gates"])
    assert set(b["cli"]) == {"leaf1", "spine2"}


def test_every_mutation_has_an_inverse_op():
    c = ch.validate({"kind": "replace_hardware", "targets": ["leaf5"], "start": "01:00"})
    ops = pl.operations(c)
    back = pl.rollback_ops(ops)
    assert len(back) == sum(o["phase"] in ("drain", "change") for o in ops)
    assert all(b["old"] != b["new"] for b in back)
