"""Invented test lab: one intended policy, written for four devices, and the packets that check it."""

CASES = [
    ("Staff to web portal", "10.20.4.15", "10.50.1.10", 443, "permit"),
    ("Staff to app API", "10.20.4.15", "10.50.1.10", 8443, "permit"),
    ("Staff straight to database", "10.20.4.15", "10.50.2.20", 5432, "deny"),
    ("Web server to database", "10.50.1.10", "10.50.2.20", 5432, "permit"),
    ("Admin jump host SSH", "10.20.99.5", "10.50.1.10", 22, "permit"),
    ("Staff laptop SSH", "10.20.4.15", "10.50.1.10", 22, "deny"),
    ("Guest Wi-Fi to web portal", "10.30.7.7", "10.50.1.10", 443, "deny"),
    ("Quarantined laptop to portal", "10.20.66.6", "10.50.1.10", 443, "deny"),
]

CISCO_ASA = """! Lab device asa-lab-01
object network WEB
 host 10.50.1.10
object network DB
 host 10.50.2.20
object network QUARANTINE
 subnet 10.20.66.0 255.255.255.0
object-group service WEB-PORTS tcp
 port-object eq https
 port-object eq 8443
access-list OUTSIDE_IN extended permit tcp 10.20.0.0 255.255.0.0 object WEB object-group WEB-PORTS
access-list OUTSIDE_IN extended permit tcp object WEB object DB eq 5432
access-list OUTSIDE_IN extended permit tcp host 10.20.99.5 10.50.0.0 255.255.0.0 eq ssh
access-list OUTSIDE_IN extended deny ip object QUARANTINE any
access-list OUTSIDE_IN extended deny ip any any log
access-group OUTSIDE_IN in interface outside
"""

JUNIPER_SRX = """# Lab device srx-lab-01
set security address-book global address WEB 10.50.1.10/32
set security address-book global address DB 10.50.2.20/32
set security address-book global address STAFF 10.20.0.0/16
set security address-book global address QUARANTINE 10.20.66.0/24
set security address-book global address JUMP 10.20.99.5/32
set security address-book global address SERVERS 10.50.0.0/16
set applications application app-8443 protocol tcp
set applications application app-8443 destination-port 8443
set security policies from-zone users to-zone servers policy quarantine match source-address QUARANTINE
set security policies from-zone users to-zone servers policy quarantine match destination-address any
set security policies from-zone users to-zone servers policy quarantine match application any
set security policies from-zone users to-zone servers policy quarantine then deny
set security policies from-zone users to-zone servers policy staff-web match source-address STAFF
set security policies from-zone users to-zone servers policy staff-web match destination-address WEB
set security policies from-zone users to-zone servers policy staff-web match application [ junos-https app-8443 ]
set security policies from-zone users to-zone servers policy staff-web then permit application-services idp-policy lab-ips
set security policies from-zone users to-zone servers policy web-db match source-address WEB
set security policies from-zone users to-zone servers policy web-db match destination-address DB
set security policies from-zone users to-zone servers policy web-db match application app-5432
set security policies from-zone users to-zone servers policy web-db then permit
set security policies from-zone users to-zone servers policy jump-ssh match source-address JUMP
set security policies from-zone users to-zone servers policy jump-ssh match destination-address SERVERS
set security policies from-zone users to-zone servers policy jump-ssh match application junos-ssh
set security policies from-zone users to-zone servers policy jump-ssh then permit
set applications application app-5432 protocol tcp
set applications application app-5432 destination-port 5432
"""

PALO_ALTO = """# Lab device pan-lab-01
set address WEB ip-netmask 10.50.1.10/32
set address DB ip-netmask 10.50.2.20/32
set address STAFF ip-netmask 10.20.0.0/16
set address QUARANTINE ip-netmask 10.20.66.0/24
set address JUMP ip-netmask 10.20.99.5/32
set address SERVERS ip-netmask 10.50.0.0/16
set service tcp-web protocol tcp port 443,8443
set service tcp-pg protocol tcp port 5432
set service tcp-ssh protocol tcp port 22
set rulebase security rules "quarantine" source QUARANTINE
set rulebase security rules "quarantine" action deny
set rulebase security rules "staff-web" source STAFF
set rulebase security rules "staff-web" destination WEB
set rulebase security rules "staff-web" service tcp-web
set rulebase security rules "staff-web" action allow
set rulebase security rules "web-db" source WEB
set rulebase security rules "web-db" destination DB
set rulebase security rules "web-db" service tcp-pg
set rulebase security rules "web-db" action allow
set rulebase security rules "jump-ssh" source JUMP
set rulebase security rules "jump-ssh" destination SERVERS
set rulebase security rules "jump-ssh" service tcp-ssh
set rulebase security rules "jump-ssh" action allow
"""

CHECK_POINT = """# Lab policy package cp-lab-01
mgmt_cli add host name WEB ip-address 10.50.1.10
mgmt_cli add host name DB ip-address 10.50.2.20
mgmt_cli add host name JUMP ip-address 10.20.99.5
mgmt_cli add network name STAFF subnet 10.20.0.0 mask-length 16
mgmt_cli add network name QUARANTINE subnet 10.20.66.0 mask-length 24
mgmt_cli add network name SERVERS subnet 10.50.0.0 mask-length 16
mgmt_cli add service-tcp name app-8443 port 8443
mgmt_cli add service-tcp name postgres port 5432
mgmt_cli add access-rule layer Network position bottom name quarantine source QUARANTINE action Drop
mgmt_cli add access-rule layer Network position bottom name staff-web source STAFF destination WEB service.1 https service.2 app-8443 action Accept
mgmt_cli add access-rule layer Network position bottom name vendor-support source STAFF destination DB service postgres action Accept time.1 maintenance-window
mgmt_cli add access-rule layer Network position bottom name web-db source WEB destination DB service postgres action Accept
mgmt_cli add access-rule layer Network position bottom name jump-ssh source JUMP destination SERVERS service ssh action Accept
mgmt_cli add access-rule layer Network position bottom name cleanup action Drop
"""

DEVICES = {
    "cisco-asa": ("Cisco ASA", CISCO_ASA),
    "juniper-srx": ("Juniper SRX", JUNIPER_SRX),
    "palo-alto": ("Palo Alto PAN-OS", PALO_ALTO),
    "check-point": ("Check Point", CHECK_POINT),
}
