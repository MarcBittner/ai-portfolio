import type { Wish } from "./plan";

export const START_WISH: Wish = { day: 21, minutes: 55, weeks: 26, must: [], out: [] };
export const SAMPLE = `# People | cleared for | must still reach for their work
[people]
Line staff | Line 2; Controlled drawings; Finished drones | Line 1; Line 2; Finished drones
Design engineers | Line 2; Controlled drawings; Signing key | Engineering room; Line 2; Signing key
Agency temps | Line 2 | Line 2; Receiving dock
Machine vendor | Line 2 | Line 2; Remote machine service
Cleaning crew | Line 2 | Line 2; Engineering room
Truck drivers | - | Receiving dock

# What must be protected
[things]
Line 2
Controlled drawings
Signing key
Finished drones

# Id | doors or network | name | from | to | who | uses in a shift | also needs
[ways]
D1 | doors | Front door, badge | Outside | Lobby | Line staff; Design engineers; Agency temps; Machine vendor; Cleaning crew | 180 | -
D2 | doors | Line 1 door, badge | Lobby | Line 1 | Line staff; Design engineers | 120 | -
D3 | doors | Line 2 door, badge | Lobby | Line 2 | Line staff; Design engineers; Agency temps; Machine vendor; Cleaning crew | 240 | -
D4 | doors | Yard gate, delivery slip | Outside | Receiving dock | Truck drivers; Agency temps; Line staff | 40 | -
D5 | doors | Roll-up door, stands open while a truck unloads | Receiving dock | Line 2 | anyone | 40 | -
D6 | doors | Engineering door, badge | Lobby | Engineering room | Design engineers; Cleaning crew | 90 | -
D7 | doors | Server closet, key hangs on a hook | Engineering room | Server closet | anyone | 4 | -
D8 | doors | Cage door, badge | Line 2 | Finished drones | Line staff | 50 | -
N1 | network | Work screens on Line 2 stay logged in | Line 2 | Controlled drawings | anyone | 220 | -
N2 | network | Wall ports on Line 2 are live | Line 2 | Factory network | anyone | 6 | -
N3 | network | Test bench password is taped to the bench | Line 2 | Test bench password | anyone | 60 | -
N4 | network | Remote service line for the placement machine | Outside | Factory network | Machine vendor | 2 | -
N5 | network | Service login on the placement machine | Factory network | Remote machine service | Machine vendor | 2 | -
N6 | network | Drawing server takes the test bench password | Factory network | Controlled drawings | anyone | 30 | Test bench password
N7 | network | Firewall rule for firmware updates | Factory network | Signing key | anyone | 4 | Test bench password
N8 | network | Door control page is on the factory network and opens the cage | Factory network | Finished drones | anyone | 2 | Test bench password
N9 | network | Build server console never locks | Server closet | Signing key | anyone | 6 | -
N10 | network | Engineering workstations stay logged in | Engineering room | Controlled drawings | anyone | 150 | -

# Name | closes | still lets through | owner | days until in place | $ once | $ a week | seconds added to each use | NIST SP 800-171 r2
[fixes]
Badge tap on each Line 2 screen | N1 | Line staff; Design engineers | CISO | 18 | 14000 | 0 | 6 | 3.1.1, 3.5.1
Printed step cards without drawings, screens off | N1 | Line staff; Design engineers | CISO | 3 | 0 | 900 | 10 | 3.8.1
Guard at the roll-up door while trucks unload | D5 | Line staff; Agency temps | FSO | 5 | 0 | 2900 | 5 | 3.10.1, 3.10.3
Two-door lock at the dock, one door opens at a time | D5 | Line staff; Agency temps | FSO | 60 | 38000 | 0 | 20 | 3.10.1, 3.10.5
Roll-up door stays shut, parts go round the yard | D5 | - | FSO | 1 | 0 | 0 | 240 | 3.10.1
Own login for each person at the test bench | N3; N6; N7; N8 | - | CISO | 35 | 9500 | 0 | 4 | 3.5.1, 3.5.2
Drawing server only for the engineering network | N6 | - | CISO | 20 | 7000 | 0 | 0 | 3.1.3, 3.13.1
Firmware updates through a one-way folder | N7 | - | CISO | 12 | 4000 | 0 | 0 | 3.13.1, 3.13.6
Door control on its own network | N8 | - | FSO + CISO | 7 | 1800 | 0 | 0 | 3.10.5, 3.13.1
Lock the wall ports to known machines | N2 | Line staff; Design engineers | CISO | 10 | 6000 | 0 | 0 | 3.1.1, 3.5.2
End the vendor's remote service line | N4 | - | CISO | 1 | 0 | 0 | 0 | 3.1.12
Cleaners stay out of engineering | D6 | Design engineers | FSO | 1 | 0 | 0 | 0 | 3.10.1
Closet key with the security desk | D7 | Design engineers | FSO | 1 | 0 | 0 | 120 | 3.10.5
Workstations lock when the badge is pulled | N10 | Design engineers | CISO | 20 | 5500 | 0 | 2 | 3.1.10
Workstations lock after five minutes | N10 | Design engineers | CISO | 2 | 0 | 0 | 10 | 3.1.10
Second padlock on the cage | D8; N8 | Line staff | FSO | 1 | 200 | 0 | 30 | 3.10.1`;
