# Claims and what was run

- "Services come from a plan with their rhythm, and each one is played through the rules, seen or not." | tests/test_rehearsal.py:66 | pytest: the month-end file has no log line and is still found
- "Nothing broken is not enough." | tests/test_rehearsal.py:93 | pytest: a permit ip any any keeps the services alive and the wave is still on hold
- "AWS and Azure rules cannot end by themselves, so there the date is only in the description." | src/cutover/fix.py:109 | read: the end date goes into a time range only for the ASA
- "It refuses a second copy of a line, as an ASA does, so a right permit that stands too low is moved." | tests/test_rehearsal.py:239 | pytest, and wave 2 of the sample in a browser. Not tried on a real ASA
- "Wave 2 opens on Hold: it would stop 4 services." | tests/test_rehearsal.py:32 | pytest, and the page in a browser
- "The draft gets seven new narrow rules, and the permit from line 42 moves above the deny." | src/cutover/fix.py:52 | the buttons pressed in a browser: 7 rules written and 1 rule moved
- "Test connections: one address per staff and device segment, without a login, to 12 servers on five ports." | src/cutover/rehearse.py:11 | counted by hand in plan.yaml: 12 single addresses
- "That is 300 in the sample." | src/cutover/sample/plan.yaml:23 | by hand: 5 staff and device segments x 12 servers x 5 ports. 290 pass, because AWS does not admit the 100.64.0.0/16 the acquired office is translated to (2 servers x 5 ports)
