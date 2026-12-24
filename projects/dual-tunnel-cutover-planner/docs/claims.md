# Claims in the README and what backs them

- "In the submitted order 4 of 5 sites go dark, an hour after a paste that looked fine, and 8 pastes become impossible." | tests/test_planner.py:44 | pytest: sites, minute 60 and the eight refused pastes C07 to C14 worked out by hand; read on the page
- "Each hub change is split in two: **GO, STOP AFTER STEP 16**, and every site keeps all its paths." | tests/test_planner.py:91 | pytest with two paths required: 19 steps, none loses a path; 4 hours of 15-minute steps leave room for 16
- "The new plan has 8 safe steps, and the hubs keep the old suite because CALDER needs it." | tests/test_planner.py:119 | pytest, and pressed in the browser
- "Faults that no order can cure, with the config line and a fix" | src/tunnelplan/findings.py:26 | checked on the end state, where every change is in, so order plays no part; the three sample faults each show a fix
- "A normal circuit takes 1390 bytes, the satellite one 1290." | tests/test_wire.py:28 | by hand: 1500 to 1446 to 1390, 1400 to 1346 to 1290
- "If a dropped tunnel would let inner packets follow the default route out, that state is refused, even for a site that may go dark." | tests/test_planner.py:170 | pytest with the site allowed to go dark; the exemption for a site that leaked from the start is planner.py `leaking`
- "**NO SAFE ORDER** means the reachable safe states ran out." | src/tunnelplan/planner.py:122 | search ends with an empty heap; compared with brute force over every order of a six-change package
- "If the search limit comes first, the page says **NOT PROVEN**." | src/tunnelplan/planner.py:120 | pytest with a limit of three states
- "The tests compare the planner with that recording." | tests/test_lab.py:22 | pytest: 66 packet sizes and ten tunnel outcomes
- "On Junos the last clear drops all IPsec tunnels of the gateway." | src/tunnelplan/runbook.py:25 | read in the downloaded runbook: the command names no peer
- "The search stops at 40,000 states or 6 seconds." | src/tunnelplan/planner.py:10 | read the constants and the check in the search loop
- "Up to 40 gateways and 60 changes." | src/tunnelplan/main.py:23 | a 40-gateway, 45-change package was answered in under a second
