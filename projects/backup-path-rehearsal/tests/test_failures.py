"""Each failure of a backup path, on the sample network, against answers worked out by hand from the configs."""

from conftest import edit

from backuppath.network import load
from backuppath.state import State
from backuppath.trace import check


def broken(results):
    return {n for n, r in results.items() if not r.ok}




def by_name(files, *down):
    net = load(files)
    state = State(net, down)
    return {s.name: check(state, s) for s in net.services}


def test_everything_holds_in_normal_running(files):
    assert not broken(by_name(files))
    assert all(not d.unread for d in load(files).devices.values())


def test_paths_in_normal_running(files):
    r = by_name(files)["Storage replication to site B"]
    assert [h.node for h in r.there.hops] == ["stor-a", "ce-a1", "ce-b1", "stor-b"]
    assert [h.node for h in r.back.hops] == ["stor-b", "ce-b1", "ce-a1", "stor-a"]


def test_missing_vlan_shows_only_when_spanning_tree_moves(files):
    r = by_name(files, "ce-a1")["Storage replication to site B"]
    assert r.failure.kind == "arp"
    assert r.failure.data["gaps"] == [("ce-a2", "Eth-Trunk20", 30)]
    assert load(files).devices["ce-a2"].text(r.failure.line) == "port trunk allow-pass vlan 10 110 120"
    assert by_name(files, "ce-a2")["Storage replication to site B"].ok


def test_segmentation_opens_when_the_backup_gateway_has_no_filter(files):
    name = "Tenant VMs to hypervisor management"
    before = by_name(files)[name]
    assert before.ok and before.failure.node == "ce-a1"
    during = by_name(files, "ce-a1")[name]
    assert during.delivered and not during.ok


def test_backup_circuit_with_small_mtu_drops_only_large_packets(files):
    r = by_name(files, "wave-1")
    assert r["Storage replication to site B"].failure.kind == "mtu"
    assert r["Storage replication to site B"].failure.node == "ce-a2"
    assert r["Management between the sites"].ok


def test_reply_is_lost_when_the_second_edge_does_not_announce_the_prefix(files):
    r = by_name(files, "edge-a1")
    tenant = r["Tenant VMs to the Internet"]
    assert (tenant.delivered, tenant.answered, tenant.direction) == (True, False, "reply")
    assert tenant.failure.kind == "unannounced" and tenant.failure.node == "edge-a2"
    assert r["Web shop from the Internet"].direction == "request"
    # The older prefix is in both lists, so what uses it survives.
    assert r["Customer portal from the Internet"].ok
    assert r["Office VPN to hypervisor management"].ok


def test_two_windows_that_are_fine_alone_cut_the_internet_together(files):
    files = edit(files, "edge-a2.conf", "prefix-list PUBLIC 198.51.100.0/24",
                 "prefix-list PUBLIC 198.51.100.0/24\nset policy-options prefix-list PUBLIC 203.0.113.0/24")  # fmt: skip
    assert not broken(by_name(files, "edge-a1"))
    assert not broken(by_name(files, "isp-2"))
    assert len(broken(by_name(files, "edge-a1", "isp-2"))) == 4


def test_firewall_stays_on_dead_links_when_subinterfaces_are_not_monitored(files):
    net = load(files)
    assert State(net, ["ce-a1"]).active["fw-a"] == "fw-a/secondary"
    blind = edit(edit(files, "fw-a.cfg", "monitor-interface outside\n", ""), "fw-a.cfg", "monitor-interface inside\n", "")
    state = State(load(blind), ["ce-a1"])
    assert state.active["fw-a"] == "fw-a/primary"
    assert state.stuck == {"fw-a": ["outside", "inside"]}
    assert not by_name(blind, "ce-a1")["Customer portal from the Internet"].ok


def test_prefix_longer_than_24_is_not_heard(files):
    for f in ("edge-a1.conf", "edge-a2.conf"):
        files = {**files, f: files[f].replace("203.0.113.0/24", "203.0.113.0/25")}
    assert by_name(files)["Web shop from the Internet"].failure.kind == "unannounced"


def test_vpn_needs_mirrored_access_lists_and_a_common_proposal(files):
    name = "Office VPN to hypervisor management"
    wrong = edit(files, "fw-office.cfg", "protocol esp encryption aes-256", "protocol esp encryption aes")
    assert "proposal" in by_name(wrong)[name].failure.text
    narrow = edit(files, "fw-a.cfg", "extended permit ip object MGMT-NET", "extended permit ip host 10.1.10.99")
    assert by_name(narrow)[name].failure.kind == "tunnel"


def test_ospf_mtu_mismatch_keeps_junos_neighbours_apart(files):
    bad = edit(files, "edge-a2.conf", "xe-0/0/1 mtu 9192", "xe-0/0/1 mtu 1514")
    state = State(load(bad))
    assert state.ospf_faults
    # Huawei does not compare MTUs unless told to, which is why the small backup circuit goes unnoticed.
    uneven = edit(files, "ce-b1.cfg", " ip address 10.255.1.6", " mtu 9000\n ip address 10.255.1.6")
    assert any(n[0] == "ce-b1" for n in State(load(uneven)).adjacency["ce-a2"])


def test_spanning_tree_picks_root_by_priority_and_blocks_the_far_end(files):
    state = State(load(files))
    assert set(state.stp_root.values()) >= {"ce-a1"}
    assert state.stp_blocked == {("acc-a1", "Eth-Trunk2")}
    swapped = edit(files, "ce-a2.cfg", "priority 8192", "priority 0")
    assert State(load(swapped)).stp_blocked == {("acc-a1", "Eth-Trunk1")}


def test_loop_is_reported_when_spanning_tree_is_off(files):
    off = edit(files, "acc-a1.cfg", "stp mode rstp", "stp disable")
    assert State(load(off)).loops
    assert not State(load(off), ["ce-a2"]).loops


def test_lacp_on_one_side_only_keeps_the_bundle_down(files):
    bad = edit(files, "ce-a2.cfg", "description edge-a2\n port link-type trunk\n undo port trunk allow-pass vlan 1\n"
               " port trunk allow-pass vlan 200\n mode lacp-static",
               "description edge-a2\n port link-type trunk\n undo port trunk allow-pass vlan 1\n"
               " port trunk allow-pass vlan 200\n mode manual load-balance")  # fmt: skip
    state = State(load(bad))
    assert len(state.bundle_faults) == 2
    assert ("edge-a2", "ae0") not in state.by_port


def test_minimum_links_takes_a_thin_bundle_down(files):
    thin = edit(files, "cabling.yaml", "  - ce-a1:40GE1/0/2 -- ce-a2:40GE1/0/2\n", "")
    assert ("ce-a1", "Eth-Trunk1") in State(load(thin)).by_port
    thin = edit(thin, "ce-a1.cfg", "allow-pass vlan 10 30 110 120 200 201 900\n",
                "allow-pass vlan 10 30 110 120 200 201 900\n least active-linknumber 2\n")  # fmt: skip
    assert ("ce-a1", "Eth-Trunk1") not in State(load(thin)).by_port


def test_vrrp_masters_split_when_the_routers_cannot_hear_each_other(files):
    cut = edit(files, "ce-a2.cfg", "allow-pass vlan 10 30 110 120 200 201 900", "allow-pass vlan 10 30 110 200 201 900")
    # VLAN 120 still meets nobody else on ce-a2, because the access switch blocks that uplink.
    assert any("10.1.120.1" in n for n in State(load(cut)).notes)
