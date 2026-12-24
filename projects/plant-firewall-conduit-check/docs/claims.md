# Claims in the README and what backs them

Browser means Chromium at 1360 and 390 px against the container with 192 MB of memory and half a processor.

- "It names one packet, `10.10.50.23` to `10.20.0.11` on tcp/502, accepted by policy 8." | tests/test_rules.py:36 | pytest and browser
- "It lists the 4 devices the rule reaches, the safety PLC among them." | src/conduitcheck/sample.py:90 | browser; by hand: `grp-fueling-skid` has four members, each a single address, and policy 8 sits above the deny
- "Policy 8 never matches a packet, because policy 5 above it takes the traffic first." | tests/test_rules.py:46 | pytest and browser; by hand: policy 5 denies corp to ot-cell for all addresses and services, so nothing is left for policy 8
- "The integrator reaches the fill PLC through the jump host, and the 4 required flows still work." | src/conduitcheck/sample.py:45 | pytest tests/test_rules.py; browser shows four required flows ticked
- "The laptop still cannot reach the safety PLC: **DENY** by policy 5 `DENY-IT-TO-OT`." | tests/test_rules.py:181 | pytest from four source hosts; browser with the lookup
- "Taking away the blocks above it leaves what that policy decides, so a port nobody thought to test still shows up." | tests/test_rules.py:218 | pytest with 60 random configs: single packets and the block arithmetic agree
- "Limit: it covers TCP, UDP and ICMP between the five declared subnets." | src/conduitcheck/sample.py:20 | read the zone table
- "**A setting it does not model stops the check.**" | src/conduitcheck/fortios.py:201 | pytest tests/test_rules.py with negate, a user group and a routing block; settings listed in `IGNORED` pass through, as the limit says
- "With more than 200 visitors who applied a change, the oldest one starts again." | src/conduitcheck/app.py:22 | pytest tests/test_api.py with the limit set to 3 and five visitors
- "One that splits into too many address and port blocks is refused, so a check does not hang." | tests/test_rules.py:205 | pytest; a sweep of changes up to 8,000 characters took at most 0.7 s each
- "An accept rule that uses an address outside the declared subnets is not passed." | tests/test_rules.py:166 | pytest
