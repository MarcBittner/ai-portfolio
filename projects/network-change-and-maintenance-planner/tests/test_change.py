import pytest

from netchange import change as ch
from netchange import fabric as fb


def cr(cid):
    return next(c for c in ch.SEEDED if c["id"] == cid)


@pytest.mark.parametrize("c", ch.SEEDED, ids=lambda c: c["id"])
def test_seeded_verdicts(c):
    assert ch.assess(c)["verdict"] == c["expect"]


def test_optic_swap_loses_one_link_and_no_tenant_is_hurt():
    a = ch.assess(cr("CR-101"))
    assert a["lost_links"] == ["leaf1-spine2"]
    assert all(t["impact"] == "none" for t in a["tenants"].values())


def test_spine_drain_removes_one_link_per_leaf():
    a = ch.assess(cr("CR-103"))
    assert len(a["lost_links"]) == len(fb.LEAVES)
    assert a["leaves"]["leaf4"]["util"] == pytest.approx(1000 / 1200, abs=0.001)


def test_afternoon_reject_names_the_tenant_window_and_suggests_one():
    a = ch.assess(cr("CR-102"))
    assert any("Inference serving" in r and "03:00-07:00" in r for r in a["reasons"])
    assert a["suggested_window"] == {"start": "03:00", "end": "04:00"}


def test_two_spines_at_once_is_oversubscribed_and_rolling_passes():
    a = ch.assess(cr("CR-104"))
    assert any("oversubscribed" in r for r in a["reasons"])
    assert a["suggested_window"] is None
    assert a["alternative"]["ok"] and a["alternative"]["total_minutes"] == 120


def test_paired_leaf_rehomes_demand_to_its_pair():
    a = ch.assess(cr("CR-107"))
    assert a["leaves"]["leaf3"]["demand"] == 1650 and a["leaves"]["leaf3"]["util"] > 1
    assert "leaf4" not in a["leaves"]


def test_single_homed_leaf_takes_its_tenant_down():
    a = ch.assess(cr("CR-106"))
    assert a["tenants"]["t-hpc"]["impact"] == "down"
    assert any("written notice" in c for c in a["conditions"])


def test_scale_out_checks_spine_port_budget():
    one, two = ch.assess(cr("CR-108")), ch.assess(cr("CR-109"))
    assert any("spine3" in c and "no free port" in c for c in one["conditions"])
    assert any("spine3 has 1 free port" in r for r in two["reasons"])


def test_window_must_fit_inside_the_quiet_window_end():
    late = {**cr("CR-103"), "start": "06:30"}
    assert ch.assess(late)["verdict"] == ch.REJECT


@pytest.mark.parametrize("bad", [
    {"kind": "nope", "targets": ["spine1"], "start": "03:00"},
    {"kind": "upgrade_nos", "targets": [], "start": "03:00"},
    {"kind": "upgrade_nos", "targets": ["spine9"], "start": "03:00"},
    {"kind": "replace_optic", "targets": ["leaf1-spine9"], "start": "03:00"},
    {"kind": "upgrade_nos", "targets": ["spine1"], "start": "25:99"},
    {"kind": "upgrade_nos", "targets": ["spine1"], "start": "soon"},
    {"kind": "add_leaf", "targets": ["leaf1"], "start": "03:00"},
])
def test_bad_requests_are_refused(bad):
    with pytest.raises(ch.ChangeError):
        ch.assess(bad)
