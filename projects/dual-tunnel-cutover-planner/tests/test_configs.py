from tunnelplan import ios, junos

IOS = """hostname A
vrf definition BLACK
!
crypto ikev2 proposal OLD
 encryption aes-cbc-256 aes-cbc-128
 integrity sha256
 group 14 19
crypto ikev2 policy P
 match fvrf BLACK
 proposal OLD
crypto ikev2 profile PEERS
 authentication remote rsa-sig
 authentication local ecdsa-sig
 lifetime 7200
crypto ipsec transform-set T esp-aes 256 esp-sha256-hmac
 mode tunnel
crypto ipsec profile PROT
 set transform-set T
 set ikev2-profile PEERS
interface GigabitEthernet1
 vrf forwarding BLACK
 ip address 192.0.2.1 255.255.255.0
interface Tunnel1
 ip mtu 1390
 tunnel source GigabitEthernet1
 tunnel destination 198.51.100.1
 tunnel mode ipsec ipv4
 tunnel vrf BLACK
 tunnel protection ipsec profile PROT
ip route 10.0.0.0 255.0.0.0 Tunnel1
ip route 10.0.0.0 255.0.0.0 Null0 250
"""


def ios_tunnel(text, *changes):
    cfg = ios.load(text)
    notes = [n for c in changes for n in ios.apply(cfg, c)]
    return ios.view(cfg).tunnels["Tunnel1"], notes


def test_ios_reads_a_tunnel():
    t, _ = ios_tunnel(IOS)
    assert (t.local, t.peer, t.mtu, t.ike_life, t.child_life, t.problems) == (
        "192.0.2.1", "198.51.100.1", 1390, 7200, 3600, [])
    assert t.ike[0].encr == {"aes-cbc-256", "aes-cbc-128"} and t.ike[0].groups == {14, 19}
    assert t.ike[0].prf == {"sha256"}
    assert (t.esp[0].encr, t.esp[0].integ) == ("aes-cbc-256", "sha256")
    assert (t.auth_local, t.auth_remote) == ("ecdsa-sig", {"rsa-sig"})


def test_ios_edit_replaces_single_values_and_adds_to_lists():
    t, notes = ios_tunnel(IOS, """crypto ikev2 proposal NEW
encryption aes-gcm-256
prf sha384
group 20
exit
crypto ikev2 policy P
proposal NEW
crypto ipsec transform-set N esp-gcm 256
crypto ipsec profile PROT
set transform-set N
set pfs group20
interface Tunnel1
ip mtu 1300
""")
    assert notes == []
    assert [p.name for p in t.ike] == ["OLD", "NEW"]
    assert [e.encr for e in t.esp] == ["aes-gcm-256"]
    assert (t.pfs, t.mtu) == (20, 1300)


def test_ios_no_removes_and_reports_what_it_cannot_model():
    t, notes = ios_tunnel(IOS, "crypto ikev2 policy P\n no proposal OLD\nbanner motd hello\n")
    assert t.ike == [] and "no IKEv2 proposal" in t.problems[0]
    assert any("banner motd hello" in n for n in notes)


def test_ios_policy_without_match_fvrf_does_not_serve_a_front_door_vrf():
    t, _ = ios_tunnel(IOS.replace(" match fvrf BLACK\n proposal", " proposal"))
    assert "match fvrf BLACK" in t.problems[0]


def test_ios_routes_keep_administrative_distance():
    v = ios.view(ios.load(IOS))
    assert [(r.target, r.distance) for r in v.routes] == [("Tunnel1", 1), ("Null0", 250)]


JUNOS = """set system host-name B
set interfaces ge-0/0/0 unit 0 family inet address 10.1.1.2/24
set interfaces st0 unit 1 family inet mtu 1360
set security ike proposal OLD authentication-method rsa-signatures
set security ike proposal OLD dh-group group14
set security ike proposal OLD authentication-algorithm sha-256
set security ike proposal OLD encryption-algorithm aes-256-cbc
set security ike policy P proposals [ OLD ]
set security ike gateway G ike-policy P
set security ike gateway G address 10.9.9.2
set security ike gateway G external-interface ge-0/0/0.0
set security ike gateway G version v2-only
set security ipsec proposal E protocol esp
set security ipsec proposal E encryption-algorithm aes-256-cbc
set security ipsec proposal E authentication-algorithm hmac-sha-256-128
set security ipsec policy Q proposals E
set security ipsec vpn V bind-interface st0.1
set security ipsec vpn V ike gateway G
set security ipsec vpn V ike ipsec-policy Q
"""


def test_junos_reads_a_tunnel_and_edits_it():
    cfg = junos.load(JUNOS)
    t = junos.view(cfg).tunnels["st0.1"]
    assert (t.local, t.peer, t.mtu, t.ike_life, t.problems) == ("10.1.1.2", "10.9.9.2", 1360, 28800, [])
    assert t.df_copied is False
    notes = junos.apply(cfg, """set interfaces st0 unit 1 family inet mtu 1300
set security ipsec policy Q perfect-forward-secrecy keys group20
set security ipsec vpn V df-bit copy
delete security ike policy P proposals GONE
""")
    t = junos.view(cfg).tunnels["st0.1"]
    assert (t.mtu, t.pfs, t.df_copied) == (1300, 20, True)
    assert len(notes) == 1 and "GONE" in notes[0]


def test_junos_braces_read_the_same_as_set_lines():
    braces = """interfaces { ge-0/0/0 { unit 0 { family inet { address 10.1.1.2/24; } } } }
security { ike { policy P { proposals [ A B ]; } } }"""
    assert junos.load(braces) == junos.load(
        "set interfaces ge-0/0/0 unit 0 family inet address 10.1.1.2/24\nset security ike policy P proposals [ A B ]")


def test_junos_gateway_left_on_ikev1_is_reported():
    t = junos.view(junos.load(JUNOS.replace("set security ike gateway G version v2-only\n", ""))).tunnels["st0.1"]
    assert "IKEv1" in t.problems[0]
