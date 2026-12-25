# Claims

- "Press Load in the card Withdrawal path v1 (as drawn by the team). The verdict is HOLD, with critical threats and an exposure score of 314." | src/cdtm/engine.py:148 | pressed it in headless Chromium: HOLD, 16 critical, exposure 314
- "Under Biggest wins, press Apply on the first row." | src/cdtm/static/index.html:65 | heading is in the page
- "Exposure drops to 294, and a line counts what closed since you loaded the design." | src/cdtm/static/index.html:64 | pressed Apply: 314 to 294, "Since you loaded it" line shown
- "Threats come from the design." | src/cdtm/engine.py:118 | POSTed v2 with a copied component: mitigated count rose from 48 to 52
- "Rules run over flows, processes, stores, signers and outside parties, so a component sent through the API with its settings is scored by the same rules." | src/cdtm/engine.py:123 | same POST
- "The verdict is a fixed rule." | src/cdtm/engine.py:154 | loaded the three samples and set restore_tested: HOLD, SHIP WITH CONDITIONS, SHIP, HOLD
- "Any open critical threat means HOLD, and so do three high ones." | src/cdtm/engine.py:155 | read the branches; v1 and Lightning show HOLD with criticals
- "A suggested change is measured before it is shown." | src/cdtm/engine.py:205 | tests/test_engine.py next-change test passes; Apply removed the listed 20
- "Threats that are not open stay visible." | src/cdtm/engine.py:137 | v1 shows 28 mitigated; Apply moved one to mitigated
- "That also covers a check that does not fit the part, such as traffic inside one zone." | src/cdtm/engine.py:41 | v1 flow f5 is plain inside one zone; F1:f5 shows mitigated
- "Result: the verdict, the open exposure (the sum of likelihood times impact), and counts by rating and by STRIDE, a common set of six threat types." | src/cdtm/engine.py:9 | STRIDE map has six entries
- "Some bodies of the wrong shape, such as a component that is not an object, end in a server error." | src/cdtm/model.py:123 | POST /api/analyze with components ["x"]: HTTP 500

## Not run

- Try it steps on the live address: this session's network refuses the host. They were run against a local server in headless Chromium.

## Pictures

- Pending.

## Unsure

- Nothing listed.
