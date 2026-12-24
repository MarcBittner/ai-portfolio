"""A GO must not hide a loop, an unread line or a drain that only fails while two windows overlap."""

import pytest
from conftest import edit

from backuppath import parse_huawei, runbook
from backuppath.network import load
from backuppath.plan import Rehearsal, headline
from backuppath.repair import repair


def judge(files, wid):
    r = Rehearsal(load(files))
    v = r.judge(next(w for w in r.net.windows if w.id == wid))
    return v, headline(v, r.net)


@pytest.fixture
def repaired(files):
    return repair(repair(files, "w2").files, "w3").files


def test_a_loop_that_is_already_there_is_never_a_go(files):
    v, line = judge(edit(files, "acc-a1.cfg", "stp mode rstp", "stp disable"), "w1")
    assert v.status == "nogo"
    assert "loop" in line and "before anything is touched" in line


def test_a_repair_that_would_close_a_loop_is_refused(files):
    # VLAN 30 is only kept free of a loop by the trunk entry that is missing on ce-a2.
    off = edit(files, "acc-a1.cfg", "stp mode rstp", "stp disable")
    off = edit(off, "ce-a2.cfg", "allow-pass vlan 10 110 120", "allow-pass vlan 999")
    found = repair(off, "w2")
    assert not any(" port trunk allow-pass vlan 30" in f.commands for f in found.fixes)
    assert any("loop" in why for _, why in found.left)


def test_an_unread_line_met_only_during_an_overlap_asks_for_a_look_by_hand(repaired):
    # Storage replication uses ce-a2 only while ce-a1 is down, so the uplink window alone never meets that line.
    odd = edit(repaired, "ce-a2.cfg", "interface Vlanif30\n", "interface Vlanif30\n traffic-policy STEER inbound\n")
    odd["services.yaml"] = "services:\n  - {name: Storage, from: stor-a, to: stor-b, port: tcp/3260, packet: 9000}\n"
    assert judge(odd, "w4")[0].status == "go"
    odd = edit(odd, "windows.yaml", '"22:00"', '"23:00"')
    v, _ = judge(odd, "w4")
    assert not any(x.broken for x in v.views)
    assert v.status == "check" and v.unread[0][2] == "traffic-policy STEER inbound"


def test_a_drain_that_only_fails_in_the_overlap_is_left_out(repaired):
    # The second uplink is down for the last half hour. Taking edge-a1 out of BGP by hand would cut the last one.
    late = edit(edit(repaired, "windows.yaml", '"23:15"', '"00:30"'), "windows.yaml", '"22:00"', '"23:00"')
    v, _ = judge(late, "w2")
    assert v.status == "go" and {"ce-a1", "isp-2"} in [set(x.down) for x in v.views]
    book = runbook.build(late, "w2")
    assert "edge-a1" not in [s.device for s in book.drain]
    assert any("edge-a1" in x for x in book.skipped)


@pytest.mark.parametrize("line", ["stp mode vbst", "interface 10GE1/0/1\n stp root-protection", "interface 10GE1/0/1\n stp loop-protection"])
def test_spanning_tree_settings_that_are_not_modelled_are_flagged(line):
    assert parse_huawei.parse("x", "x.cfg", line + "\n").unread
