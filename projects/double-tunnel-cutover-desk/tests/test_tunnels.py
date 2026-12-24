from datetime import timedelta

import pytest
from helpers import DAY, change, lab_input

from twotunnel import pki, sample
from twotunnel.tunnels import Lab, esp_size, inside_mtu

UP = {"outer": True, "inner": True}
DOWN = {"outer": False, "inner": False}


def test_sample_runs_today_which_is_why_nobody_has_noticed():
    lab = Lab(lab_input())
    assert lab.running() == UP
    assert lab.links["outer"].ike[0] == "AES-CBC-256 / SHA-256 / group 14"
    assert lab.links["inner"].ike[0] == "AES-CBC-256 / SHA-384 / group 20"


def test_power_cut_at_the_far_site_is_a_deadlock_and_at_the_near_site_is_not():
    """What the page shows for the button "Cut power at Harbor"."""
    lab = Lab(lab_input())
    state, events = lab.cold("B")
    assert state == DOWN
    assert any("harbor-outer" in e and "http://10.10.1.10/outer.crl" in e and "outer tunnel" in e for e in events)
    # Ridge reaches the outer CRL on its own Gray network, and Harbor still holds its cached copy.
    assert lab.cold("A")[0] == UP


LOCAL_CRL = """crypto pki certificate map NEAR 10
 issuer-name co lab outer ca
crypto pki trustpoint OUTER-CA
 match certificate NEAR override cdp url http://10.20.1.10/outer.crl"""


def test_local_crl_copy_ends_the_deadlock_only_if_a_server_really_has_it():
    fixed = change(lab_input(), "B-outer", LOCAL_CRL)
    assert Lab(fixed).cold("B")[0] == UP
    fixed["crl_servers"] = fixed["crl_servers"].replace("http://10.20.1.10/outer.crl\n", "")
    assert Lab(fixed).cold("B")[0] == DOWN


def test_inner_crl_behind_the_inner_tunnel_stops_only_the_inner_tunnel():
    s = change(change(lab_input(), "B-outer", LOCAL_CRL), "B-inner",
               "set security pki ca-profile INNER-CA revocation-check crl url http://192.168.10.10/inner.crl")
    assert Lab(s).cold("B")[0] == {"outer": True, "inner": False}


def test_expired_crl_takes_down_both_tunnels_on_the_day_and_not_before():
    # The sample outer CRL runs out 12 days after the sample day, at noon.
    assert Lab(lab_input(as_of=(DAY + timedelta(days=11)).isoformat())).running() == UP
    late = Lab(lab_input(as_of=(DAY + timedelta(days=12)).isoformat()))
    assert late.running() == DOWN
    assert any("ran out" in f for f in late.links["outer"].faults)


@pytest.mark.parametrize("cmds, word", [
    ("crypto ikev2 policy OUTER\n no proposal LEGACY", "IKE"),
    ("crypto ipsec profile OUTER\n set transform-set CNSA-ESP", "ESP"),
    ("crypto ipsec profile OUTER\n set pfs group21", "rekey"),
    ("crypto ikev2 profile OUTER\n no pki trustpoint OUTER-CA", "certificate"),
    ("crypto ikev2 profile OUTER\n authentication local pre-share", "authentication"),
    ("ip access-list extended BLACK-IN\n no permit esp host 203.0.113.2 host 198.51.100.2", "ESP"),
])
def test_one_sided_changes_that_drop_the_outer_tunnel_drop_the_inner_with_it(cmds, word):
    lab = Lab(change(lab_input(), "A-outer", cmds))
    assert lab.running() == DOWN
    assert any(word in f for f in lab.links["outer"].faults), lab.links["outer"].faults


def test_revoked_certificate_is_refused():
    s = lab_input()
    lab = Lab(s)
    serial = lab.stores["B-outer"].local["OUTER-CA"].serial_number
    ca = lab.stores["A-outer"].ca["OUTER-CA"]
    s["crls"] += pki.pem(pki.make_crl(ca, lab.now - timedelta(hours=1), 30, (serial,)))
    lab = Lab(s)
    assert lab.running() == DOWN
    assert any("revoked" in f for f in lab.links["outer"].faults)


def test_inner_route_that_misses_the_outer_tunnel_is_seen():
    lost = Lab(change(lab_input(), "A-outer", "no ip route 10.20.1.0 255.255.255.0 Tunnel10"))
    assert any("198.51.100.1, outside" in f for f in lost.links["inner"].faults)
    # A cable between the two Gray networks carries the inner tunnel without the outer one.
    s = change(lab_input(), "A-inner", "delete routing-options static route 10.20.1.0/24\n"
               "set interfaces ge-0/0/2 unit 0 family inet address 10.20.1.9/24")
    assert Lab(s).links["inner"].bare == ["A-inner"]


def test_packet_sizes_worked_out_by_hand():
    # Tunnel-mode ESP with AES-GCM: 20 IP + 8 ESP + 8 IV + data + pad to 4 with 2 trailer bytes + 16 tag.
    assert esp_size(1346, "aes-gcm-256", None) == 1400
    assert esp_size(1347, "aes-gcm-256", None) == 1404
    assert inside_mtu(1400, "aes-gcm-256", None) == 1346
    # AES-CBC with SHA-256: 20 + 8 + 16 IV + 1328 (83 blocks) + 16 = 1388. One more block would be 1404.
    assert inside_mtu(1400, "aes-cbc-256", "sha256") == 1326
    assert esp_size(1326, "aes-cbc-256", "sha256") == 1388


def test_sample_dates_follow_the_day():
    assert sample.build(DAY)["as_of"] == "2026-03-02"
