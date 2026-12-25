# Claims

- "Code decides the status." | src/atoep/engine.py:27 | scans of the three snapshots
- "A missing field fails." | src/atoep/engine.py:12 | Test the checks tab: fails when field missing
- "High-severity failures block." | src/atoep/engine.py:75 | current: 5 blockers, hardened: passes with one moderate
- "A model draft is checked before it is shown." | src/atoep/draft.py:17 | verify on a wrong draft for an implemented control returned none
- "The page reports readiness, not authorization." | src/atoep/engine.py:91 | Controls and readiness tab
- "Plain rules set whether a check passes, what blocks and when each item is due: 30 days for high severity, 90 for moderate." | src/atoep/library.py:56 | POA&M due dates on the page
- "Keep Claims portal account, as found selected and press Run the scan." | src/atoep/library.py:88 | browser: 13 failed
- "The dark panel shows 13 failed checks, \"gate: FAILED\" and \"exit code 1\"." | src/atoep/engine.py:113 | browser: 13 failed, gate FAILED
- "Press Pipeline gate, choose Pull request: Terraform plan for a reporting service and press Run the scan: three findings block." | src/atoep/library.py:110 | browser: 3 BLOCK lines
- "Limit: the reading rests on 15 checks over invented exports." | src/atoep/library.py:3 | Test the checks lists A01 to A15

## Not run

- The live address: this session's network refuses the host. Steps were run on a local server with a headless browser.
- No real model. Reword with model was run with no gateway.

## Pictures

pending

## Unsure

none
