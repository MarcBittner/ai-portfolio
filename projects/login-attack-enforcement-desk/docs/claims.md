# Claims checked for the README

- "The note's digits are checked against the replay." | src/loginwatch/note.py:29 | tests/test_rules.py::test_model_note_with_a_wrong_number_is_replaced passed; live page showed "Every number matches the replay"
- "A rule moves one step at a time." | src/loginwatch/rules.py:103 | POST /api/rules monitor to block returned 409 in tests
- "The limit: going back to a looser mode is always allowed." | src/loginwatch/rules.py:101 | read refusal(); tests/test_rules.py
- "Blocking is refused above 0.5% of real sign-ins." | src/loginwatch/rules.py:106 | live page: attestation rule block refused, 43 sign-ins, 1.8%
- "Each rule is measured on its own over the hour." | src/loginwatch/rules.py:90 | read per_rule()
- "A finding closes only when a retest is marked passed." | src/loginwatch/bounty.py:50 | live page Retest passed on BB-198; tests
- "A challenge is assumed to stop every script and to be passed by each real player, so real results would be worse." | src/loginwatch/rules.py:66 | read replay()
- "Accounts taken over falls from 62 to 40." | src/loginwatch/rules.py:66 | live page, step 1
- "Takeovers fall to 0, 43 real players get an extra step, and the block is refused." | src/loginwatch/rules.py:99 | live page, step 2
- "Privacy: there is no sign-in." | src/loginwatch/api.py:56 | read the routes
- "Modes, findings, the route-check fix and the audit list are shared by each visitor of one server, and anyone can reset them." | src/loginwatch/api.py:23 | one module-level state dict
- "The limit: commas and leading zeros are ignored, so "6,2" passes as 62, and two figures swapped, a wrong unit or a wrong sentence in words also get through." | src/loginwatch/note.py:24 | second reader, fake gateway: "6,2" and "062" accepted as 62

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
