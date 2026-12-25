# Claims checked for the README

- "Code picks the cause." | src/tsdb_expert/agent.py:192 | ./run.sh eval 48 tickets PASS; live Investigate on ticket 1 showed the board with one cause supported
- "A model draft is checked before it replaces the built-in reply." | src/tsdb_expert/narrate.py:26 | ./run.sh test (46 passed); live reply marked checked against the evidence cells
- "The page labels where the reply came from." | src/tsdb_expert/narrate.py:52 | live reply labelled with the fallback model name; local run has no gateway
- "A change is drafted, not made." | src/tsdb_expert/api.py:107 | live Approve: approved (simulated), audit entry by visitor
- "A false alarm gets no change." | src/tsdb_expert/agent.py:232 | live Gaps in a graph, Investigate: proposed change None
- "1,200 series become 12 in the simulator." | src/tsdb_expert/agent.py:49 | live ticket 1 cell c8: 1,200 before, 12 after
- "The fix is a recording rule, not a longer timeout: 62,215,200 samples scanned become 172,800." | src/tsdb_expert/agent.py:49 | live ticket 2 cell c8
- "Scores for the agent on 48 generated tickets, with a pass or fail gate" | src/tsdb_expert/evaluate.py:12 | live Eval tab: all 48, gate PASS
- "The newest 200 investigations are kept." | src/tsdb_expert/api.py:21 | read the code

## Not run
- serve with a gateway set: none available here; the live demo was used for the model reply.
- Reject button: read in code, not pressed.

## Pictures
- pending

## Unsure
- none
