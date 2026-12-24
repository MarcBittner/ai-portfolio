# Where the README claims come from

- "Four config changes appear, each with the line that proves it." | tests/test_repair.py:15 | pytest compares the four changes with a list worked out by hand from the configs, and the first quoted line with its place in the file; pressed in the browser
- "Two of them, about packet size, only show once the first is in place." | tests/test_repair.py:21 | rehearsed the sample with ce-a1 down: the failure is the missing VLAN 30; with VLAN 30 added it is the 1500 byte MTU on ce-a2, then on ce-b1
- "Press the **Move to** button, which offers 00:30." | tests/test_repair.py:47 | by hand: isp-2 is down from 23:30 for 60 minutes, so 00:30 is the first quarter hour after it; pytest and pressed in the browser
- "All four windows are **GO**." | tests/test_repair.py:49 | walked the five steps in the browser at 1360 and 390 px and read the four verdicts
- "So it finds a lost reply, or a link where a ping passes and a 9000 byte packet does not." | tests/test_failures.py:49 | pytest: replication with 9000 byte packets fails on wave-2 while tcp/22 on the same path works; the lost reply is the test after it
- "It knows six kinds of repair; for the rest it names the fault and stops." | src/backuppath/repair.py:108 | counted the branches: firewall monitoring, VLAN, packet size, filter, announced prefix, static route; pytest covers each and two refusals
- "Changes that break a listed service, close a switching loop, or are not needed for the window are dropped." | tests/test_verdicts.py:29 | tried spanning tree off on acc-a1: the VLAN change was offered before this check existed, and is refused now
- "A drain step that would cut a listed service, also while another window overlaps, is left out with the reason." | tests/test_verdicts.py:49 | moved ce-a1 to 23:00 so that isp-2 drops halfway: draining edge-a1 would cut the last uplink, and is left out
- "A flagged line on a box the traffic crosses turns GO into **CHECK BY HAND**." | tests/test_verdicts.py:38 | added a traffic-policy line to a box that is crossed only while two windows overlap
- "**Limits:** 400 kB of files, 30 devices, 40 services, 12 windows." | src/backuppath/network.py:14 | read the constants on lines 14 to 17; pytest sends more than 400 kB and gets a 422, and more than 900 kB a 413
