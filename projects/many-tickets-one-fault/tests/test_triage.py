"""The sample morning, worked out by hand from the logs before the code was written."""
import re

import pytest

from faultdesk import triage
from faultdesk.evidence import Unreadable

CORE = "core-sw1.log"
QUICK = {"target": "CORE-SW1", "text": "interface Gi1/0/2\n switchport trunk allowed vlan 20"}
GOOD = {"target": "CORE-SW1", "text": "interface Gi1/0/2\n switchport trunk allowed vlan add 20"}


def fault(report, kind):
    return next(f for f in report["faults"] if f["kind"] == kind)


def edit(files, name, old, new):
    assert old in files[name], old
    return files | {name: files[name].replace(old, new)}


def rehearse(files, proposal, changes=()):
    return triage.rehearse(files, list(changes), proposal)


def tags(items):
    return {i["asset"] for i in items}


def test_fifteen_tickets_are_five_faults_and_two_desk_jobs(files):
    r = triage.report(files, [])
    assert [(f["kind"], len(f["tickets"]), len(f["devices"])) for f in r["faults"]] == [
        ("trunk", 6, 10), ("scope_full", 3, 4), ("acl", 2, 4), ("err_disabled", 1, 2), ("wrong_vlan", 1, 1)]
    assert {t["asset"] for t in r["tickets"] if t["state"] == "clean"} == {"WS-303", "WS-102"}
    assert sum(len(f["tickets"]) for f in r["faults"]) + 2 == 15


def test_every_fault_points_at_the_line_that_causes_it(files):
    r = triage.report(files, [])
    expect = {"trunk": "switchport trunk allowed vlan 30,40,99", "acl": "25 deny ip any 10.20.10.0",
              "err_disabled": "bpduguard", "scope_full": "10.20.50.21", "wrong_vlan": "Gi1/0/22"}
    for kind, text in expect.items():
        for e in fault(r, kind)["evidence"]:
            assert files[e["file"]].splitlines()[e["line"] - 1].strip() == e["text"].strip()
        assert any(text in e["text"] for e in fault(r, kind)["evidence"]), kind


def test_the_command_without_add_fixes_six_tickets_and_cuts_off_the_rest(files):
    t = rehearse(files, QUICK)
    assert t["verdict"] == "refused" and len(t["fixed_tickets"]) == 6
    # Eight phones and two printers sit on the VLANs that would vanish from the trunk.
    assert tags(t["broken"]) == {f"PH-{n}" for n in range(201, 209)} | {"PRN-201", "PRN-202"}
    assert t["lost_switches"] == ["IDF2-SW1"]


def test_the_command_with_add_is_safe_and_applying_it_clears_the_fault(files):
    t = rehearse(files, GOOD)
    assert t["verdict"] == "safe" and len(t["fixed_tickets"]) == 6 and len(t["fixed"]) == 10
    assert not t["broken"] and not t["lost_switches"]
    after = triage.report(files, [GOOD])
    assert [f["kind"] for f in after["faults"]] == ["scope_full", "acl", "err_disabled", "wrong_vlan"]
    assert [f["letter"] for f in after["faults"]] == ["B", "C", "D", "E"]
    assert sum(t["state"] == "fixed" for t in after["tickets"]) == 6


def test_every_suggested_fix_passes_its_own_rehearsal_and_they_all_fit_together(files):
    changes = []
    while (r := triage.report(files, changes))["faults"]:
        fix = r["faults"][0]["fix"]
        t = rehearse(files, fix, changes)
        assert t["verdict"] == "safe", t
        changes.append({"target": fix["target"], "text": fix["text"]})
        assert len(changes) <= 5
    assert len(changes) == 5 and not [t for t in r["tickets"] if t["state"] == "fault"]
    assert all(p["open"] == [] for p in r["policy"])


def test_every_shortcut_is_refused_for_its_own_reason(files):
    r = triage.report(files, [])
    acl = rehearse(files, fault(r, "acl")["shortcut"])
    assert acl["verdict"] == "refused" and not acl["broken"]
    assert {p["check"] for p in acl["opened"]} == {
        "Printers stay out of the domain controller", "Printers stay out of the internet"}
    scope = rehearse(files, fault(r, "scope_full")["shortcut"])
    assert scope["verdict"] == "refused" and "SCREEN-1" in scope["conflicts"][0]
    assert rehearse(files, fault(r, "trunk")["shortcut"])["lost_switches"] == ["IDF2-SW1"]


def test_acl_fix_moves_the_permit_above_the_deny(files):
    fix = fault(triage.report(files, []), "acl")["fix"]
    assert fix["text"].split("\n") == ["ip access-list extended PRINTERS-IN", " no 30",
                                       " 24 permit tcp any host 10.20.10.11 eq 445"]


def test_scope_fix_stops_before_the_fixed_address(files):
    fix = fault(triage.report(files, []), "scope_full")["fix"]
    assert fix["target"] == "DHCP"
    assert fix["text"] == "Set-DhcpServerv4Scope -ScopeId 10.20.50.0 -StartRange 10.20.50.10 -EndRange 10.20.50.39"


def test_freeing_one_lease_helps_one_dock_only(files):
    mac = re.search(r'"10.20.50.15","10.20.50.0","([^"]+)"', files["dhcp-leases.csv"])[1]
    t = rehearse(files, {"target": "DHCP", "text": f"Remove-DhcpServerv4Lease -ScopeId 10.20.50.0 -ClientId {mac}"})
    assert len(t["fixed"]) == 1 and len(fault(triage.report(files, []), "scope_full")["devices"]) == 4


def test_an_expired_lease_does_not_fill_a_scope(files):
    f = files | {"dhcp-leases.csv": files["dhcp-leases.csv"].replace("3/14/2026", "3/8/2026")}
    assert "scope_full" not in [x["kind"] for x in triage.report(f, [])["faults"]]


def test_a_fault_hidden_behind_another_one_shows_up_in_the_rehearsal(files):
    # Six of the ten cut-off desks get an address once the trunk is fixed; the other four find the scope full.
    leases = files["dhcp-leases.csv"].count('"10.20.20.0"')
    f = edit(files, "dhcp-scopes.csv", '"10.20.20.50","10.20.20.200"', f'"10.20.20.50","10.20.20.{50 + leases + 1 + 6 - 1}"')
    t = rehearse(f, GOOD)
    # The moved desk is on VLAN 1 and takes no address, so only the ten compete for seven.
    assert len(t["fixed"]) == 7 and [n["kind"] for n in t["next_faults"]] == ["scope_full"]


def test_the_same_vlan_missing_at_both_ends_is_one_fault_with_two_changes(files):
    f = edit(files, "idf2-sw1.log", "allowed vlan 20,30,40,99", "allowed vlan 30,40,99")
    r = triage.report(f, [])
    assert len(r["faults"][0]["tickets"]) == 6 and r["faults"][0]["kind"] == "trunk"
    first = r["faults"][0]["fix"]
    left = triage.report(f, [first])["faults"][0]
    assert left["kind"] == "trunk" and left["fix"]["target"] != first["target"]
    assert "trunk" not in [x["kind"] for x in triage.report(f, [first, left["fix"]])["faults"]]


def test_a_dead_server_port_is_one_fault_for_everybody(files):
    f = edit(files, CORE, "interface GigabitEthernet1/0/11\n", "interface GigabitEthernet1/0/11\n shutdown\n")
    top = triage.report(f, [])["faults"]
    port = next(x for x in top if x["kind"] == "port_shutdown")
    assert "Gi1/0/11" in port["title"] and {"WS-303", "WS-101"} <= tags(port["devices"])


@pytest.mark.parametrize("old, new, kind", [
    (" ip helper-address 10.20.10.10\n", "", "relay"),
    (" ip helper-address 10.20.10.10\n", " ip helper-address 10.20.10.250\n", "relay"),
    ("ip route 0.0.0.0 0.0.0.0 10.20.90.1", "!", "route"),
    ("interface Vlan20\n", "interface Vlan20\n shutdown\n", "gateway"),
])
def test_other_faults_are_named(files, old, new, kind):
    text = files[CORE]
    at = text.index(old, text.index("interface Vlan20") if "helper" in old else 0)
    f = files | {CORE: text[:at] + new + text[at + len(old):]}
    # Desks that hold a lease do not need the relay. The ten behind the trunk have none, so mend the trunk first.
    assert kind in [x["kind"] for x in triage.report(f, [GOOD])["faults"]]


def test_a_reply_blocked_by_an_access_list_is_seen(files):
    # Without "established" the printers can still be reached but can not answer.
    f = edit(files, CORE, " 10 permit tcp any any established\n", "")
    r = triage.report(f, [])
    trace = [x for x in r["faults"] if x["kind"] == "acl"]
    assert any("answer" in x["title"].lower() or "answer" in x["why"].lower() for x in trace)


def test_rollback_restores_the_old_state_exactly(files):
    r = triage.report(files, [])
    for f in r["faults"]:
        t = rehearse(files, f["fix"])
        assert t["rollback"]["proven"], f["kind"]
    assert rehearse(files, GOOD)["rollback"]["text"] == (
        "interface GigabitEthernet1/0/2\n switchport trunk allowed vlan 30,40,99")


def test_moving_a_meeting_room_dock_to_the_staff_network_opens_a_blocked_path(files):
    t = rehearse(files, {"target": "IDF3-SW1", "text": "interface Gi1/0/15\n switchport access vlan 20"})
    assert t["verdict"] == "refused" and t["opened"]


def test_a_change_that_does_nothing_says_so(files):
    assert rehearse(files, {"target": "CORE-SW1", "text": "interface Gi1/0/3\n switchport trunk allowed vlan add 20"}
                  )["verdict"] == "no_effect"


def test_an_unread_line_stops_the_verdict(files):
    t = rehearse(files, GOOD | {"text": GOOD["text"] + "\n switchport protected"})
    assert t["verdict"] == "not_tested" and t["lines"][-1]["level"] == "error"


def test_inventory_differences_are_listed(files):
    r = triage.report(files, [])
    assert [(d["asset"], d["recorded"], d["seen"]) for d in r["drift"]] == [
        ("WS-106", "IDF1-SW1 Gi1/0/6", "IDF1-SW1 Gi1/0/22")]
    assert [(u["switch"], u["port"]) for u in r["unlisted"]] == [("IDF3-SW1", "Gi1/0/7")]


def test_a_ticket_for_an_unknown_asset_is_kept_apart(files):
    f = files | {"tickets.csv": files["tickets.csv"] + "INC-9,2026-03-09 09:00,WS-999,Help\n"}
    assert triage.report(f, [])["tickets"][-1]["state"] == "unknown"


@pytest.mark.parametrize("name, old, new, words", [
    ("inventory.csv", "A4-BB-6D-19-48-A2", "nonsense", "MAC"),
    ("inventory.csv", "asset,type,user", "a,b,c", "recogni"),
    ("checks.csv", "SRV-FILE1,tcp", "SRV-NONE,tcp", "SRV-NONE"),
    ("dhcp-scopes.csv", "10.20.50.21", "10.20.5x.21", "address"),
    (CORE, "25 deny ip any 10.20.10.0 0.0.0.255 log", "25 deny object-group WEB any any", "access list"),
])
def test_unreadable_evidence_names_the_file_and_line(files, name, old, new, words):
    with pytest.raises(Unreadable) as e:
        triage.report(edit(files, name, old, new), [])
    assert any(words in p["message"] and p["file"] == name for p in e.value.problems)


@pytest.mark.parametrize("gone", ["tickets.csv", "inventory.csv", "checks.csv", CORE])
def test_a_missing_file_is_named(files, gone):
    with pytest.raises(Unreadable):
        triage.report({k: v for k, v in files.items() if k != gone}, [])


def test_files_are_known_by_content_not_by_name(files):
    odd = {f"x{i}.txt": v.replace("\n", "\r\n") for i, v in enumerate(files.values())}
    assert len(triage.report(odd, [])["faults"]) == 5


@pytest.mark.parametrize("old, new, kind", [
    (" 10 permit tcp any any established\n", "", "acl"),
    (" 30 permit tcp any host 10.20.10.11 eq 445\n", "", "acl"),
    (" 20 permit udp any host 10.20.10.10 eq domain\n 25", " 24 permit udp any host 10.20.10.10 eq domain\n 25", "acl"),
    ("interface Vlan40\n", "interface Vlan40\n shutdown\n", "gateway"),
    ("vlan 40\n name PRINTERS\n", "", "vlan_missing"),
    ("interface GigabitEthernet1/0/12\n", "interface GigabitEthernet1/0/12\n shutdown\n", "port_shutdown"),
])
def test_suggestions_outside_the_sample_also_pass_their_rehearsal(files, old, new, kind):
    f = edit(files, CORE, old, new)
    fix = fault(triage.report(f, []), kind)["fix"]
    t = rehearse(f, fix)
    # Printers without a gateway or a VLAN are stopped by the access list next, so mending those closes nothing yet.
    hidden = kind in ("gateway", "vlan_missing")
    assert t["verdict"] == ("step" if hidden else "safe") and t["rollback"]["proven"], t["record"]
    assert not hidden or [n["kind"] for n in t["next_faults"]] == ["acl"]


def test_a_trunk_over_a_port_channel_uses_the_channel_settings(files):
    core = files[CORE].replace(" switchport trunk allowed vlan 30,40,99\n", " channel-group 2 mode active\n").replace(
        "interface Vlan1\n", "interface Port-channel2\n switchport trunk allowed vlan 30,40,99\n switchport mode trunk\n!\n"
        "interface Vlan1\n", 1)
    top = triage.report(files | {CORE: core}, [])["faults"][0]
    assert top["kind"] == "trunk" and len(top["devices"]) == 10
    assert top["fix"]["text"] == "interface Port-channel2\n switchport trunk allowed vlan add 20"
    assert rehearse(files | {CORE: core}, top["fix"])["verdict"] == "safe"


def test_one_switch_and_three_lists_are_enough():
    f = {"s": "hostname ONE\nip routing\ninterface Gi1/0/1\n switchport access vlan 20\ninterface Gi1/0/2\n shutdown\n"
              "interface Vlan20\n ip address 10.9.20.1 255.255.255.0\n",
         "i": "asset,type,user,mac,switch,port,static_ip\nPC1,pc,ann,00-11-22-33-44-55,ONE,Gi1/0/1,10.9.20.5\n"
              "NAS,server,,00-11-22-33-44-66,ONE,Gi1/0/2,10.9.20.9\n",
         "c": "check,from,to,protocol,port,expect\nFiles,pc,NAS,tcp,445,allow\n",
         "t": "ticket,opened,asset,text\nT1,2026-03-09 08:00,pc1,No files\n"}
    r = triage.report(f, [])
    assert [x["kind"] for x in r["faults"]] == ["port_shutdown"] and r["tickets"][0]["state"] == "fault"
    assert any("show interfaces status" in g for g in r["gaps"])


def unplug(files, port="Gi1/0/2 "):
    line = next(x for x in files["idf1-sw1.log"].split("\n") if x.startswith(port))
    return edit(files, "idf1-sw1.log", line, line.replace("connected ", "notconnect"))


def test_no_command_mends_a_loose_cable(files):
    f = unplug(files)
    assert "has no link" in fault(triage.report(f, []), "port_down")["title"]
    t = rehearse(f, {"target": "IDF1-SW1", "text": "interface Gi1/0/2\n shutdown\n no shutdown"})
    assert not t["fixed"] and t["verdict"] == "no_effect"
    assert "no link" in t["lines"][-1]["message"]


def test_a_device_that_no_check_covers_is_not_called_a_desk_job(files):
    f = files | {"tickets.csv": files["tickets.csv"] + "INC-9,2026-03-09 09:00,SRV-DC1,Slow\n"}
    assert triage.report(f, [])["tickets"][-1]["state"] == "unchecked"


@pytest.mark.parametrize("line", [
    " ip address 10.20.21.1 255.255.255.0 secondary", " switchport mode dynamic auto", "interface GigabitEthernet0/0.20",
])
def test_a_saved_line_that_could_change_the_answer_is_listed(files, line):
    f = edit(files, CORE, "interface Vlan20\n", f"interface Vlan20\n{line}\n") if line[0] == " " else edit(
        files, CORE, "interface Vlan20\n", f"{line}\n!\ninterface Vlan20\n")
    assert any(line.strip() in g for g in triage.report(f, [])["gaps"])
    assert not triage.report(files, [])["gaps"]


def test_commands_are_read_whatever_the_case(files):
    t = rehearse(files, {"target": "IDF1-SW1", "text": "Interface Gi1/0/9\nShutdown\nNo shutdown"})
    assert t["verdict"] == "safe"
