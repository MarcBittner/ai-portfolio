# Claims in the README

- "Read the top: all 8 branches are green alone, and merged together 4 checks go red." | web/src/words.test.ts:81 | `npm test`, and read in Chromium
- "The first one is open: 116 of 200 visitors pay another price than they saw." | web/src/words.test.ts:81 | counted by the rule over 200 invented visitors; counted again in a separate Python script
- "The answer is refused: it mends the price, but 112 of 200 patients now see another price on their second device." | web/src/words.test.ts:81 | pressed in Chromium
- "The second answer passes, and 5 branches can go instead of 4." | web/src/engine.test.ts:44 | pressed in Chromium
- "No set holds both, because a paused patient would still be sent medication." | web/sample/branches/pause/checks.ts:7 | both marks ticked in Chromium; `npm test`
- "Its check also passes without the change." | web/src/engine.test.ts:39 | `npm test`, and read in Chromium
- "The sample has a clash of three branches that no two of them show." | web/src/engine.test.ts:32 | `npm test` runs each of the three pairs and the group: 149 - 40 - 30 = 79, below the cost of 95
- "The limit: ten branches, and only faults that somebody wrote a check for." | web/src/engine.ts:6 | three branches added to the eight in Chromium: the eleventh was refused
- "If none of a branch's own checks fails on the shared code without the branch, the branch goes back." | web/src/engine.ts:117 | `npm test`, and own code with an empty check in Chromium
- "After two refusals the app hands the order to a person." | web/src/AgentBox.tsx:9 | two bad answers from a stand-in model in Chromium; refusals also stay after a reload and after another clash is opened, pressed in Chromium
- "With no model connected, or none that gives a usable answer, the sample uses prepared answers and says so." | tests/test_server.py:79 | `pytest`; pressed with no address, a dead address, a stopped server and a stand-in model
- "A run that is silent for 8 seconds is stopped." | web/src/runner.ts:5 | a loop without an end was typed in: stopped after 8.4 seconds
- "At most 60 calls an hour." | src/mergedesk/agent.py:12 | `pytest` with the limit set to 1
