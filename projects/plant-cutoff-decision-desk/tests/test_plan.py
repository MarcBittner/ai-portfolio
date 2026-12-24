"""The sample incident worked out by hand. Loss is in dollars over 30 hours of cleaning."""

import re

import pytest

from cutoff.fortios import Config, Firewall
from cutoff.incident import Incident, SheetError, answer, assess, load_sheet
from cutoff.main import SAMPLE_CONFIG, SAMPLE_SHEET

SHEET = load_sheet(SAMPLE_SHEET)


def run(states, staff=2, hours=30, config=SAMPLE_CONFIG, sheet=SHEET, **kw):
    return answer(config, sheet, Incident(states=states, staff=staff, clean_hours=hours, **kw))


def option(a, key):
    return next(o for o in a["options"] if o["key"] == key)


def test_one_infected_office_pc_is_stopped_before_the_servers():
    a = run({"office-pcs": "suspected"})
    leave, smart = option(a, "leave"), option(a, "smallest")
    # 24 leads straight to the measuring machine; the rest of the plant is reached through the servers or the jump host
    assert set(leave["reached"]) >= {"cmm", "dnc", "cnc-panels", "oven-ctl", "pack-line", "files2"}
    assert smart["cut"] == [10, 16, 24]
    assert smart["loss"] == 0 and smart["plant_reached"] == []
    assert leave["at_stake"] == 4200 * 72 + 1100 * 48 + 6500 * 96 + 1900 * 24


def test_pulling_the_plug_by_hand():
    # two people, five jobs: dongle 20 min (due 0:30), labels 60 (due 0), batch 45 (due 1:00),
    # sign-in 60 (due 4:00), programs 90 (due 6:00).
    u = option(run({"office-pcs": "suspected"}), "unplug")
    assert u["plant_reached"] == []
    # labels start at once: packing is down for the first hour and from hour 13 (12 h of labels) to 30;
    # dongle 0:20, then paper records 1:05: heat treat is down 5 min, then from 1:05 + 16 h = 17:05 to 30.
    lines = {x["line"]: x["down_hours"] for x in u["lines"]}
    assert lines == {"Machining": 0, "Inspection": 0, "Heat treat": pytest.approx(5 / 60 + 30 - 17 - 5 / 60), "Packing": 18}
    assert u["loss"] == pytest.approx(6500 * 13 + 1900 * 18)


def test_a_suspected_file_server_moves_the_cut_and_costs_the_program_push():
    a = run({"office-pcs": "suspected", "files2": "suspected"})
    smart = option(a, "smallest")
    assert 12 in smart["cut"] and smart["plant_reached"] == []
    assert smart["lost"] == ["Program push to the machines"]
    assert smart["tasks"][0]["done"] == pytest.approx(1.5) and smart["loss"] == 0
    # labels go through the same policy on port 9100 and stay up
    assert "Labels" not in smart["lost"]


def test_with_nobody_on_site_the_line_stops_when_its_timer_runs_out():
    smart = option(run({"files2": "suspected"}, staff=0), "smallest")
    assert smart["loss"] == 4200 * 24          # six hours of programs, then down until hour 30


def test_a_confirmed_server_is_off_whatever_you_decide():
    a = run({"mes2": "confirmed"})
    for o in a["options"]:
        assert {"Batch record", "Labels"} <= set(o["lost"])


def test_the_change_is_run_and_judged_again_and_can_be_taken_back():
    a = run({"office-pcs": "suspected", "files2": "confirmed"})
    smart = option(a, "smallest")
    before = Config().run(SAMPLE_CONFIG)
    after = Config().run(SAMPLE_CONFIG).run(smart["change"])
    again = assess(Firewall(after), SHEET, Incident(states={"office-pcs": "suspected", "files2": "confirmed"}))
    assert not again["plant_reached"] and again["lost"] == smart["lost"]
    assert after.run(smart["rollback"]).tables == before.tables
    for o in a["options"]:
        assert Config().run(SAMPLE_CONFIG).run(o["change"]).run(o["rollback"]).tables == before.tables


def test_a_needed_flow_from_a_clean_host_gets_an_exception():
    # the jump host is suspected and shares nothing with the servers; its policy is cut, the program push stays
    smart = option(run({"jump2": "suspected"}), "smallest")
    assert smart["cut"] == [18] and smart["loss"] == 0
    # a file server on its own network, but behind a policy that a suspected neighbour also uses
    config = SAMPLE_CONFIG.replace('edit "dmz"\n        set ip 10.20.30.1 255.255.255.0', 'edit "dmz"\n        set ip 10.20.30.1 255.255.255.0') \
        .replace('set srcintf "dmz"', 'set srcintf "dmz" "servers"').replace(
            'set srcaddr "srv-jump2"\n        set dstaddr "grp-plant"', 'set srcaddr "all"\n        set dstaddr "grp-plant"') \
        .replace('set service "RDP" "SSH"', 'set service "ALL"')
    config = re.sub(r"    edit 12\n.*?    next\n", "", config, flags=re.DOTALL)
    smart = option(run({"jump2": "suspected"}, config=config), "smallest")
    assert smart["cut"] == [18] and smart["kept"] == ["Program push to the machines"] and smart["loss"] == 0
    assert "KEEP" in smart["change"]


def test_infection_already_in_the_plant():
    a = run({"cmm": "confirmed"})
    smart = option(a, "smallest")
    assert "ot-cnc" in a["already_inside"]
    assert {"oven-ctl", "pack-line"}.isdisjoint(smart["reached"])


def test_need_that_the_firewall_blocks_today_is_reported():
    sheet = load_sheet(SAMPLE_SHEET.replace("port: tcp/27000", "port: tcp/28000"))
    a = run({"office-pcs": "suspected"}, sheet=sheet)
    assert any("License heartbeat" in w and "tcp/28000" in w for w in a["warnings"])


@pytest.mark.parametrize("old,new,match", [
    ("line: Machining", "line: Machinng", "Machinng"),
    ("survives: 6", "survives: soon", "survives"),
    ("ip: 10.20.50.60", "ip: 10.99.0.1", "10.99.0.1"),
    ("systems:", "system:", "systems"),
    ("port: tcp/445", "port: 445", "port"),
    ("from: files2", "from: files9", "files9"),
])
def test_sheet_faults_are_plain(old, new, match):
    with pytest.raises(SheetError, match=match):
        run({}, sheet=load_sheet(SAMPLE_SHEET.replace(old, new, 1)))


def test_nothing_suspected_needs_no_cut():
    a = run({})
    assert option(a, "smallest")["cut"] == [] and option(a, "smallest")["change"] == ""


def test_a_forgotten_policy_that_no_line_needs_is_switched_off():
    smart = option(run({"office-pcs": "suspected"}), "smallest")
    assert smart["switched_off"] == [24]
    assert "edit 24\n        set status disable" in smart["change"]
    assert "edit 24\n        unset status" in smart["rollback"]


def test_what_stays_open_is_said():
    smart = option(run({"office-pcs": "suspected", "files2": "suspected"}), "smallest")
    assert [(x["policy"], x["ports"]) for x in smart["still_open"]] == [(12, ["tcp/9100"])]
    leave = option(run({"office-pcs": "suspected"}), "leave")
    assert leave["still_open"] == []           # everything there is reached already


def test_restore_order_follows_when_the_workaround_runs_out():
    a = run({"mes2": "confirmed", "lic2": "confirmed"})
    back = option(a, "smallest")["restore"]
    # Labels take one person until 1:00 and last 12 h. The other plugs in the dongle first (0:20) and has the paper
    # records at 1:05, for 16 h. The program push stops too: files2 shares a network with two infected servers.
    assert [(x["system"], x["need"], x["by"]) for x in back] == [
        ("mes2", "Labels", 13), ("mes2", "Batch record", pytest.approx(17 + 5 / 60)),
        ("files2", "Program push to the machines", None), ("lic2", "License heartbeat", None)]


def test_big_config_is_answered_in_time():
    import time
    extra = "".join(f'''    edit {n}
        set srcintf "office"
        set dstintf "ot-cnc"
        set srcaddr "srv-jump2"
        set dstaddr "all"
        set action accept
        set schedule "always"
        set service "ALL"
    next
''' for n in range(100, 390))
    config = SAMPLE_CONFIG.replace("config firewall policy\n", "config firewall policy\n" + extra)
    start = time.monotonic()
    assert option(run({"office-pcs": "suspected"}, config=config), "smallest")["cut"] == [10, 16, 24]
    assert time.monotonic() - start < 5


def test_a_line_whose_own_machine_is_confirmed_is_down_until_the_cleaning_is_done():
    a = run({"cmm": "confirmed"})
    for o in a["options"]:
        assert next(x for x in o["lines"] if x["line"] == "Inspection")["down"] == [(0, 30)]
        assert "Plug in the spare license dongle" not in [t["do"] for t in o["tasks"]]
    smart = option(a, "smallest")
    assert smart["loss"] == 1100 * 30 and smart["helpless"] == []
    assert [(x["system"], x["need"], x["by"]) for x in smart["restore"]] == [("cmm", None, 0)]
    assert a["already_inside"] == ["ot-cnc"]


def test_pulling_the_plug_leaves_deny_policies_on():
    deny = '''    edit 2
        set srcintf "any"
        set dstintf "any"
        set srcaddr "net-office"
        set dstaddr "srv-files2"
        set action deny
        set schedule "always"
        set service "ALL"
    next
'''
    config = SAMPLE_CONFIG.replace("config firewall policy\n", "config firewall policy\n" + deny)
    assert option(run({"office-pcs": "suspected"}, config=config), "unplug")["cut"] == [12, 18, 20, 24]


def test_the_cut_names_what_else_it_closes():
    smart = option(run({"office-pcs": "suspected"}), "smallest")
    assert smart["closes"] == [{"policy": 10, "from": ["office"], "to": ["servers"]},
                               {"policy": 16, "from": ["office"], "to": ["dmz"]}]


@pytest.mark.parametrize("policies", [8, 12])
def test_many_shared_needs_are_answered_in_time(policies):
    import time
    n = range(20)
    sheet = load_sheet("systems:\n" + "".join(
        f"  - {{name: i{k}, ip: 10.1.{k}.1, zone: it}}\n  - {{name: o{k}, ip: 10.2.{k}.1, zone: ot}}\n" for k in n)
        + "lines: [{name: L, cost_per_hour: 10}]\nneeds:\n" + "".join(
        f"  - {{name: n{k}, line: L, from: i{k % 20}, to: o{k % 20}, port: tcp/445, survives: {k % 5}, "
        f"workaround: {{do: x, minutes: {20 + k}}}}}\n" for k in range(24)))
    config = "config system interface\n" + "".join(
        f' edit "{z}{k}"\n set ip 10.{q}.{k}.254 255.255.255.0\n next\n' for z, q in (("i", 1), ("o", 2)) for k in n)
    config += "end\nconfig firewall policy\n" + "".join(
        f' edit {p + 1}\n set srcintf "i{p}" "i{p + 1}"\n set dstintf "o{p}" "o{p + 3}" "i{p + 5}"\n set srcaddr "all"\n'
        ' set dstaddr "all"\n set action accept\n set service "ALL"\n next\n' for p in range(policies)) + "end\n"
    start = time.monotonic()
    a = answer(config, sheet, Incident(states={"i1": "suspected", "i2": "suspected"}))
    assert option(a, "smallest")["plant_reached"] == []
    assert time.monotonic() - start < 5
