import pytest
from conftest import edit

from backuppath import merge, runbook
from backuppath.network import load, show_clock
from backuppath.plan import Rehearsal
from backuppath.repair import repair


def judge(files, wid):
    r = Rehearsal(load(files))
    return r.judge(next(w for w in r.net.windows if w.id == wid))


def test_core_switch_needs_three_repairs_and_one_hides_behind_another(files):
    assert judge(files, "w2").status == "nogo"
    found = repair(files, "w2")
    assert not found.left
    assert [(f.device, f.commands) for f in found.fixes] == [
        ("ce-a2", ["interface Eth-Trunk20", " port trunk allow-pass vlan 30"]),
        ("ce-a2", ["interface 10GE1/0/48", " mtu 9000"]),
        ("ce-b1", ["interface 10GE1/0/2", " mtu 9000"]),
        ("ce-a2", ["interface Vlanif110", " traffic-filter acl 3110 inbound"]),
    ]
    assert judge(found.files, "w2").status == "go"
    # The evidence is the peer's line, quoted from its real place.
    peer = found.fixes[0].evidence[1]
    assert files[peer.file].splitlines()[peer.line - 1].strip() == peer.text == "port trunk allow-pass vlan 10 30 110 120"


def test_every_offered_change_is_needed(files):
    found = repair(files, "w2")
    for skip in found.fixes:
        some = dict(files)
        for f in found.fixes:
            if f is not skip:
                some[f.file] = merge.apply(f.vendor, some[f.file], f.commands)
        assert judge(some, "w2").status == "nogo"


def test_edge_router_repair_then_a_better_time(files):
    found = repair(files, "w3")
    assert [f.commands for f in found.fixes] == [["set policy-options prefix-list PUBLIC 203.0.113.0/24"]]
    v = judge(found.files, "w3")
    assert v.status == "nogo" and not v.fails_alone and v.clash.others[0].id == "w4"
    assert (show_clock(v.clash.start), show_clock(v.clash.end)) == ("23:30", "00:00")
    assert show_clock(v.move_to) == "00:30"
    moved = edit(found.files, "windows.yaml", '"23:15"', '"00:30"')
    assert judge(moved, "w3").status == judge(moved, "w4").status == "go"


def test_a_notice_that_cannot_move_gets_no_new_time(files):
    v = judge(repair(files, "w3").files, "w4")
    assert v.clash and v.move_to is None


def test_no_change_is_offered_when_the_carrier_is_the_limit(files):
    small = edit(files, "cabling.yaml", "name: wave-2, mtu: 9100", "name: wave-2, mtu: 1500")
    found = repair(small, "w2")
    assert [s for s, _ in found.left] == ["Storage replication to site B"]
    assert "carrier" in found.left[0][1]
    assert judge(found.files, "w2").status == "nogo"


def test_no_change_is_offered_when_there_is_no_second_cable(files):
    single = edit(edit(files, "cabling.yaml", "  - ce-a2:10GE1/0/5 -- acc-a1:10GE1/0/47\n", ""), "cabling.yaml",
                  "  - ce-a2:10GE1/0/6 -- acc-a1:10GE1/0/48\n", "")  # fmt: skip
    found = repair(single, "w2")
    assert "Tenant VMs to the Internet" in dict(found.left)


def test_unmonitored_firewall_interfaces_are_repaired(files):
    blind = edit(edit(files, "fw-a.cfg", "monitor-interface outside\n", ""), "fw-a.cfg", "monitor-interface inside\n", "")
    found = repair(blind, "w2")
    assert any(f.commands == ["monitor-interface outside", "monitor-interface inside"] for f in found.fixes)
    assert judge(found.files, "w2").status == "go"


def test_a_stale_filter_is_brought_in_line_with_the_peer(files):
    stale = edit(files, "ce-a2.cfg", " rule 5 deny ip source 10.1.110.0 0.0.0.255 destination 10.1.10.0 0.0.0.255\n", "")
    found = repair(stale, "w2")
    commands = [c for f in found.fixes for c in f.commands]
    assert "acl number 3110" in commands and any(c.startswith(" rule 5 deny") for c in commands)
    assert judge(found.files, "w2").status == "go"


def test_a_missing_static_route_is_copied_from_the_peer(files):
    lost = edit(files, "ce-a2.cfg", "ip route-static 0.0.0.0 0.0.0.0 10.1.201.1\n", "")
    found = repair(lost, "w2")
    assert judge(found.files, "w2").status == "go"


def test_unread_lines_on_the_way_ask_for_a_look_by_hand(files):
    odd = edit(files, "ce-a1.cfg", "interface Vlanif120\n", "interface Vlanif120\n traffic-policy STEER inbound\n")
    v = judge(odd, "w1")
    assert v.status == "check" and v.unread[0][2] == "traffic-policy STEER inbound"


def test_a_service_that_is_already_down_is_said_first(files):
    v = judge(edit(files, "ce-a1.cfg", "vlan 10 30 110 120\n", "vlan 10 30 110\n"), "w1")
    assert v.already and v.status == "nogo"


def test_runbook_is_refused_until_the_window_passes(files):
    with pytest.raises(runbook.NotReady):
        runbook.build(files, "w2")


@pytest.mark.parametrize("wid", ["w1", "w2", "w3", "w4"])
def test_runbook_drains_and_restores(files, wid):
    files = edit(repair(repair(files, "w2").files, "w3").files, "windows.yaml", '"23:15"', '"00:30"')
    book = runbook.build(files, wid)
    assert "no service crosses" in book.quiet
    assert all("all 8 checks hold" in s.result for s in book.drain if s.result)
    assert book.restored
    assert book.stop_if


def test_runbook_leaves_out_a_drain_that_would_cut_a_service(files):
    # edge-a2 does not announce the newer prefix yet, so taking edge-a1 out of BGP would cut it for the whole window.
    book = runbook.build(repair(files, "w2").files, "w2")
    assert [s.device for s in book.drain] == ["fw-a/secondary", "ce-a1"]
    assert "edge-a1" in book.skipped[0] and "Web shop from the Internet" in book.skipped[0]
    assert "moves only when it goes down" in book.quiet
    assert "edge-a1" not in [s.device for s in book.back]


def test_runbook_moves_what_hangs_on_the_switch_first(files):
    book = runbook.build(repair(repair(files, "w3").files, "w2").files, "w2")
    assert [s.device for s in book.drain] == ["fw-a/secondary", "edge-a1", "ce-a1"]
    assert [s.device for s in book.back] == ["ce-a1", "edge-a1", "fw-a/primary"]
    ping = next(s for s in book.before if s.commands[0].startswith("ping"))
    assert ping.commands == ["ping -f -s 8972 10.255.1.6"] and ping.device == "ce-a2"


def test_merge_replaces_single_values_and_undoes():
    text = "interface Vlanif1\n mtu 1500\n vrrp vrid 1 priority 120\n#\nreturn\n"
    out = merge.apply("huawei", text, ["interface Vlanif1", " mtu 9000", " undo vrrp vrid 1 priority", "stp instance 0 priority 0"])
    assert out == "interface Vlanif1\n mtu 9000\n#\nstp instance 0 priority 0\nreturn\n"
    assert merge.apply("junos", "set a b priority 5\n", ["set a b priority 1", "deactivate a c"]) == \
        "set a b priority 1\ndeactivate a c\n"  # fmt: skip


def test_a_gateway_without_its_vlan_is_named_instead_of_a_missing_route(files):
    files = edit(files, "services.yaml", "services:\n",
                 "services:\n  - {name: Array check from site B, from: hv-b1, to: stor-a, port: tcp/443}\n")  # fmt: skip
    r = Rehearsal(load(files)).results(["ce-a1"])["Array check from site B"]
    assert r.failure.kind == "arp" and r.failure.node == "ce-a2"
    assert r.failure.data["gaps"] == [("ce-a2", "Eth-Trunk20", 30)]
    assert judge(repair(files, "w2").files, "w2").status == "go"
