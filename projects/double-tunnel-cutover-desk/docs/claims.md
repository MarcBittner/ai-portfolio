# Claims in the README and how each was checked

- "Both tunnels are up, and still 7 of 14 tests fail." | tests/test_api.py:24 | pytest -q, and browser walk of Try it against the container at 1360 and 390 px
- "Neither tunnel returns: harbor-outer needs a revocation list (CRL) that it can only fetch through the tunnel it is trying to start." | tests/test_tunnels.py:20 | pytest -q, and browser walk of Try it against the container at 1360 and 390 px
- "Step 5 takes the inner tunnel down, and someone has to travel to Harbor." | tests/test_plan.py:43 | pytest -q, and browser walk of Try it against the container at 1360 and 390 px
- "All 11 steps keep both tunnels up." | tests/test_plan.py:24 | pytest -q checks each step of the safe order on the sample, and browser walk of Try it against the container at 1360 and 390 px
- "Every test passes and both tunnels come back." | tests/test_api.py:31 | pytest -q, and browser walk of Try it against the container at 1360 and 390 px
- "14 tests. A finding in a configuration shows gateway and line number" | src/twotunnel/rules.py:74 | counted: 14 rules; findings about a CRL file name the CA because they have no line
- "Starting from no tunnels, the app adds a tunnel only when its route and its CRL can be reached." | src/twotunnel/tunnels.py:314 | pytest -q tests/test_tunnels.py, with near and missing CRL copies
- "What cannot be added is the deadlock." | src/twotunnel/tunnels.py:350 | pytest -q tests/test_tunnels.py: with a near copy both tunnels return, without a server they stay down
- "A step that drops a working tunnel is refused, and the search tries another." | src/twotunnel/plan.py:511 | pytest -q tests/test_plan.py, with weak inner gateways and four Cisco gateways as well
- "It stops after 4 seconds, and steps without a safe place are listed with the reason." | src/twotunnel/plan.py:13 | pytest -q tests/test_api.py with an access list of 2,500 lines
- "Tunnel lines it cannot read are listed." | tests/test_review.py:36 | nine lines that used to pass in silence were added one at a time: the test failed first and passes now
- "An IKE, IPsec, tunnel interface or certificate line that it does not understand becomes a "Check" result." | src/twotunnel/rules.py:363 | the same nine lines; after 20 lines a gateway shows how many more there are
- "`cryptography`, with real P-384 certificates and signed CRLs" | src/twotunnel/pki.py:127 | pytest -q; the samples are read back and verified

## Two numbers worked out by hand

- "1346 bytes fit": 1346 + 2 trailer bytes = 1348, a multiple of 4. Add 16 (tag), 8 (IV), 8 (ESP) and 20 (IP): 1400, the outer tunnel MTU. One byte more pads to 1352 and gives 1404. | tests/test_tunnels.py:93 | pytest -q
- "12 days": the outer CRL is published 18 days before the sample day and covers 30 days. 30 - 18 = 12. | src/twotunnel/sample.py:34 | pytest -q, and the browser walk
