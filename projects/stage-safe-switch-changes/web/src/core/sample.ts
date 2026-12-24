import type { Change, SiteFiles } from "./types";

const CORE = `hostname core-sw1
!
ip routing
ip igmp snooping querier
ip http server
!
vlan 5
 name INTERNET
vlan 10
 name STAFF
vlan 20
 name PRINT
vlan 30
 name STAGE-AUDIO
vlan 31
 name STAGE-VIDEO
vlan 40
 name DOORS-CCTV
vlan 50
 name GUEST-WIFI
vlan 99
 name MGMT
!
interface GigabitEthernet1/0/1
 description Firewall
 switchport mode access
 switchport access vlan 5
interface GigabitEthernet1/0/5
 description Door server
 switchport mode access
 switchport access vlan 40
interface GigabitEthernet1/0/6
 description Camera recorder
 switchport mode access
 switchport access vlan 40
interface GigabitEthernet1/0/11
 description Control room audio console
 switchport mode access
 switchport access vlan 30
interface GigabitEthernet1/0/24
 description spare
interface TenGigabitEthernet1/1/1
 description to stage-sw1
 switchport mode trunk
 switchport trunk allowed vlan 30,31,40,99
interface TenGigabitEthernet1/1/2
 description to office-sw1
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,31,40,99
interface TenGigabitEthernet1/1/3
 description Control room video switcher
 switchport mode access
 switchport access vlan 31
interface TenGigabitEthernet1/1/4
 description File server
 switchport mode access
 switchport access vlan 10
!
interface Vlan5
 ip address 10.0.5.2 255.255.255.0
interface Vlan10
 ip address 10.0.10.1 255.255.255.0
interface Vlan20
 ip address 10.0.20.1 255.255.255.0
interface Vlan40
 ip address 10.0.40.1 255.255.255.0
interface Vlan50
 ip address 10.0.50.1 255.255.255.0
 ip access-group GUEST-IN in
interface Vlan99
 ip address 10.0.99.1 255.255.255.0
!
ip route 0.0.0.0 0.0.0.0 10.0.5.1
ip access-list extended GUEST-IN
 permit udp any any eq bootps
 deny ip any 10.0.0.0 0.255.255.255
 permit ip any any
end
`;

const STAGE = `hostname stage-sw1
!
vlan 30
 name STAGE-AUDIO
vlan 31
 name STAGE-VIDEO
vlan 40
 name DOORS-CCTV
vlan 99
 name MGMT
!
interface GigabitEthernet1/0/1
 description Stage mic rack
 switchport mode access
 switchport access vlan 30
interface GigabitEthernet1/0/2
 description Preview encoder
 switchport mode access
 switchport access vlan 31
interface GigabitEthernet1/0/3
 description Stage door reader
 switchport mode access
 switchport access vlan 40
interface GigabitEthernet1/0/4
 description spare
interface TenGigabitEthernet1/1/1
 description to core-sw1
 switchport mode trunk
 switchport trunk allowed vlan 30,31,40,99
interface TenGigabitEthernet1/1/2
 description Stage camera
 switchport mode access
 switchport access vlan 31
!
interface Vlan99
 ip address 10.0.99.2 255.255.255.0
ip default-gateway 10.0.99.1
end
`;

const OFFICE = `hostname office-sw1
!
mls qos
!
vlan 10
 name STAFF
vlan 20
 name PRINT
vlan 30
 name STAGE-AUDIO
vlan 31
 name STAGE-VIDEO
vlan 40
 name DOORS-CCTV
vlan 99
 name MGMT
!
interface GigabitEthernet1/0/1
 description IT desk
 switchport mode access
 switchport access vlan 10
interface GigabitEthernet1/0/2
 description Reception
 switchport mode access
 switchport access vlan 10
interface GigabitEthernet1/0/3
 description Label printer
 switchport mode access
 switchport access vlan 20
interface GigabitEthernet1/0/5
 description Podcast mic box
 switchport mode access
 switchport access vlan 30
 mls qos trust dscp
interface GigabitEthernet1/0/8
 description Meeting room screen
 switchport mode access
 switchport access vlan 31
interface GigabitEthernet1/0/10
 description Lobby camera
 switchport mode access
 switchport access vlan 40
interface GigabitEthernet1/0/11
 description Front door reader
 switchport mode access
 switchport access vlan 40
interface GigabitEthernet1/0/12
 description spare desk
 shutdown
interface GigabitEthernet1/0/20
 description Lounge access point
 switchport mode trunk
 switchport trunk allowed vlan 10
interface TenGigabitEthernet1/0/1
 description to core-sw1
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,31,40,99
 mls qos trust dscp
!
interface Vlan99
 ip address 10.0.99.3 255.255.255.0
ip default-gateway 10.0.99.1
end
`;

export const SAMPLE_FILES: SiteFiles = {
  configs: { "core-sw1": CORE, "stage-sw1": STAGE, "office-sw1": OFFICE },
  cabling: `# switch port, switch port
core-sw1 Te1/1/1, stage-sw1 Te1/1/1
core-sw1 Te1/1/2, office-sw1 Te1/0/1
`,
  devices: `# device, switch, port, VLAN it needs, poe if powered by the switch
Stage mic rack, stage-sw1, Gi1/0/1, 30
Stage camera, stage-sw1, Te1/1/2, 31
Preview encoder, stage-sw1, Gi1/0/2, 31
Stage door reader, stage-sw1, Gi1/0/3, 40, poe
Control room console, core-sw1, Gi1/0/11, 30
Video switcher, core-sw1, Te1/1/3, 31
Firewall, core-sw1, Gi1/0/1, 5
Door server, core-sw1, Gi1/0/5, 40
Camera recorder, core-sw1, Gi1/0/6, 40
File server, core-sw1, Te1/1/4, 10
IT desk, office-sw1, Gi1/0/1, 10
Reception laptop, office-sw1, Gi1/0/2, 10
Label printer, office-sw1, Gi1/0/3, 20
New desk printer, office-sw1, Gi1/0/12, 20
Podcast mic box, office-sw1, Gi1/0/5, 30
Meeting room screen, office-sw1, Gi1/0/8, 31
Lobby camera, office-sw1, Gi1/0/10, 40, poe
Front door reader, office-sw1, Gi1/0/11, 40, poe
Lounge AP staff, office-sw1, Gi1/0/20, 10, poe
Lounge AP guest, office-sw1, Gi1/0/20, 50, poe
`,
  services: `# service, kind (audio, video, office), from, to (several with ;), Mbps
Stage mics, audio, Stage mic rack, Control room console, 12
Stage camera, video, Stage camera, Video switcher, 2600
Stage preview in the meeting room, video, Preview encoder, Meeting room screen, 850
Podcast mics, audio, Podcast mic box, Control room console, 6
Front door, office, Front door reader, Door server, 1
Stage door, office, Stage door reader, Door server, 1
Lobby camera, office, Lobby camera, Camera recorder, 8
Reception internet, office, Reception laptop, Firewall, 50
Reception file server, office, Reception laptop, File server, 200
Label printer, office, Reception laptop, Label printer, 1
Staff Wi-Fi, office, Lounge AP staff, Firewall, 150
Guest Wi-Fi, office, Lounge AP guest, Firewall, 100
New desk printer, office, Reception laptop, New desk printer, 1
`,
  shoots: `# shoot, start, end, services it needs (several with ;)
Sketch on the stage, 09:00, 12:30, Stage mics; Stage camera; Stage preview in the meeting room
Podcast recording, 12:40, 13:30, Podcast mics
Pick-ups on the stage, 14:00, 18:00, Stage mics; Stage camera
`,
  admin: "IT desk",
};

export const SAMPLE_CHANGES: Change[] = [
  {
    id: "guest-wifi",
    title: "Guest Wi-Fi in the lounge",
    ask: "Facilities want guest Wi-Fi on the lounge access point before visitors arrive at three.",
    goal: "Guest Wi-Fi",
    text: `! switch: core-sw1
interface TenGigabitEthernet1/1/2
 switchport trunk allowed vlan 50
! switch: office-sw1
vlan 50
 name GUEST-WIFI
interface GigabitEthernet1/0/20
 switchport trunk allowed vlan add 50
`,
  },
  {
    id: "audit",
    title: "Clean-up after the security audit",
    ask: "The audit asks to turn off services nobody uses on the core switch.",
    goal: "",
    text: `! switch: core-sw1
no ip http server
no ip igmp snooping querier
interface GigabitEthernet1/0/24
 description unused, closed after audit
 shutdown
`,
  },
  {
    id: "printer",
    title: "Printer at the new desk",
    ask: "Shipping needs a label printer at the spare desk today.",
    goal: "New desk printer",
    text: `! switch: office-sw1
interface GigabitEthernet1/0/12
 description New desk printer
 switchport mode access
 switchport access vlan 20
 no shutdown
`,
  },
  {
    id: "patchy",
    title: "Meeting room picture breaks up",
    ask: "Somebody read that turning off IGMP snooping fixes a patchy picture.",
    goal: "",
    text: `! switch: office-sw1
no ip igmp snooping vlan 31
! switch: core-sw1
no ip igmp snooping vlan 31
! switch: stage-sw1
no ip igmp snooping vlan 31
`,
  },
];

export const SAMPLE_NOW = "10:40";
