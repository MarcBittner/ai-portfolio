from datetime import UTC, datetime

import pytest
from helpers import conf, service

from holdesk.checks import apply_fix, check
from holdesk.conf import parse
from holdesk.models import Service
from holdesk.sample import sample

NOW = datetime(2026, 3, 9, 9, tzinfo=UTC)


def run(west, svc=None, east=None, repair=60):
    return check(Service(**(svc or service())), parse(east or conf()), parse(west), NOW, repair, {})


def kinds(result):
    return {f.kind for f in result.findings if f.stops}


def test_twin_configuration_is_clear():
    r = run(conf())
    assert kinds(r) == set()
    assert r.limits[0].kind == "servers"
    assert r.room == 2000  # 4 servers x 500 sessions


def test_room_subtracts_the_users_already_there():
    assert run(conf(), service(west_users=1700)).room == 300


def test_source_ports_limit_users_per_destination_server():
    # 1 address x 64,512 ports x 4 servers = 258,048 connections; at 200 a user that is 1,290 users.
    r = run(conf(snat=1), service(conns_per_user=200, sessions_per_server=5000))
    assert (r.limits[0].kind, r.limits[0].users) == ("snat", 1290)


def test_drained_servers_do_not_count_and_can_be_enabled():
    west = conf(disabled=3)
    r = run(west)
    assert r.room == 500
    [fix] = [f for f in r.fixes if f.kind == "members"]
    patched, _ = apply_fix(parse(conf()), parse(west), fix)
    again = run(patched.render())
    assert again.room == 2000
    assert again.fixes == []


def test_server_marked_down_by_its_monitor_is_not_offered_as_a_fix():
    west = conf(disabled=1).replace("session user-disabled", "session monitor-enabled").replace("user-down", "down")
    r = run(west)
    assert r.room == 1500
    assert r.fixes == []


def test_expired_certificate_stops_the_move_until_copied():
    west = conf(cert=1772841600)  # 7 March 2026
    r = run(west)
    assert kinds(r) == {"cert"}
    patched, _ = apply_fix(parse(conf()), parse(west), r.fixes[0])
    assert kinds(run(patched.render())) == set()


def test_certificate_must_outlive_the_repair():
    soon = 1773050400  # 9 March 10:00 UTC, one hour from now
    assert kinds(run(conf(cert=soon), repair=59)) == set()
    assert kinds(run(conf(cert=soon), repair=60)) == {"cert"}


def test_no_valid_certificate_on_either_side_leaves_no_fix():
    r = run(conf(cert=1), east=conf(cert=1))
    assert r.unfixable


def test_waf_that_only_watches_needs_a_fix_or_an_exception_that_covers_the_repair():
    east, west = conf(waf="enabled"), conf(waf="disabled")
    assert kinds(run(west, east=east)) == {"waf"}
    short = service(waf_exception={"by": "Duty architect", "minutes": 30})
    long = service(waf_exception={"by": "Duty architect", "minutes": 60})
    assert kinds(run(west, short, east)) == {"waf"}
    assert kinds(run(west, long, east)) == set()
    patched, _ = apply_fix(parse(east), parse(west), run(west, east=east).fixes[0])
    assert "blocking-mode enabled" in patched.render()


def test_waf_missing_or_unreadable_on_the_standby_is_not_assumed_fine():
    east = conf(waf="enabled")
    assert kinds(run(conf(), east=east)) == {"waf"}
    assert kinds(run(conf(waf="disabled").replace("blocking-mode disabled", ""), east=east)) == {"waf"}


def test_waf_not_blocking_on_either_side_is_no_new_exposure():
    assert kinds(run(conf(waf="disabled"), east=conf(waf="disabled"))) == set()


def test_missing_irule_stops_the_move_and_can_be_copied():
    east = conf(rule=True)
    r = run(conf(), east=east)
    assert kinds(r) == {"irule"}
    patched, _ = apply_fix(parse(east), parse(conf()), r.fixes[0])
    assert kinds(run(patched.render(), east=east)) == set()


def test_missing_virtual_cannot_be_fixed_in_an_incident():
    assert run("ltm pool /Common/x { }").unfixable


def test_disabled_virtual():
    west = conf().replace("pool /Common/pool_a\n", "pool /Common/pool_a\n    disabled\n", 1)
    r = run(west)
    assert kinds(r) == {"virtual_disabled"}
    patched, _ = apply_fix(parse(conf()), parse(west), r.fixes[0])
    assert kinds(run(patched.render())) == set()


def test_adding_source_addresses_skips_ones_in_use():
    west = conf(snat=1, extra="ltm node /Common/busy {\n    address 10.0.1.2\n}\n")
    svc = service(conns_per_user=500, sessions_per_server=5000)
    r = run(west, svc)
    assert r.room == 516  # 64,512 x 4 / 500
    [fix] = r.fixes
    assert "10.0.1.3" in fix.command and "10.0.1.2 " not in fix.command
    patched, _ = apply_fix(parse(conf()), parse(west), fix)
    assert run(patched.render(), svc).room >= 1000


def test_lease_pool_is_found_through_the_access_policy_and_grown():
    s = sample()
    vpn = next(x for x in s.services if x.id == "vpn")
    r = check(vpn, parse(s.east_conf), parse(s.west_conf), s.now, s.repair, {})
    assert (r.limits[0].kind, r.limits[0].users) == ("lease", 4094)
    [fix] = [f for f in r.fixes if f.kind == "lease"]
    patched, _ = apply_fix(parse(s.east_conf), parse(s.west_conf), fix)
    after = check(vpn, parse(s.east_conf), patched, s.now, s.repair, {})
    assert after.limits[0].kind == "licence"
    assert after.room == 7500 - 1100


def test_virtual_missing_on_the_primary_is_an_input_error():
    with pytest.raises(ValueError, match="vs_a"):
        run(conf(), east="ltm pool /Common/x { }")


def test_copying_a_missing_waf_policy_also_attaches_it():
    east, west = conf(waf="enabled"), conf()
    patched, _ = apply_fix(parse(east), parse(west), run(west, east=east).fixes[0])
    assert kinds(run(patched.render(), east=east)) == set()


def test_copying_over_a_damaged_policy_leaves_one_copy():
    east = conf(waf="enabled")
    west = east.replace("policy /Common/waf_a\n", "\n", 1)
    patched, _ = apply_fix(parse(east), parse(west), run(west, east=east).fixes[0])
    text = patched.render()
    assert kinds(run(text, east=east)) == set()
    assert text.count("ltm policy /Common/l7_a {") == 1
    assert text.count("/Common/l7_a { }") == 1
