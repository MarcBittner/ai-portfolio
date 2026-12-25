# Claims

- "Code picks the cause." | src/notif_agent/agent.py:93 | live app without reading the model text: cause, value and action come from the investigation; eval 56 of 56
- "A summary is checked before it is shown." | src/notif_agent/narrate.py:39 | pytest; live app showed a checked summary
- "It is rejected if it has no citation like [c1], cites a missing cell that way, leaves out the cause value, or has a free-standing number that the evidence lacks." | src/notif_agent/narrate.py:39 | read the four branches; test_narrate.py passed
- "The digits 2 and 3 are let through." | src/notif_agent/narrate.py:49 | read the allowed set
- "A model query is checked against a column list." | src/notif_agent/query.py:31 | live Ask: a reply with a bad calc was replaced by the keyword translator
- "The fix waits for a click." | src/notif_agent/api.py:128 | live Approve: status executed (simulated), audit entry shown
- "The incident about late SMS codes is already selected." | src/notif_agent/static/index.html:220 | live app on load
- "Read the conclusion: the provider sms-b explains 96% of the bad events." | src/notif_agent/events.py:52 | live app
- "Seven incidents, the query notebook, the hypothesis board, the conclusion and a question box" | src/notif_agent/events.py:52 | live app listed seven
- "Scores the agent on 56 generated incidents with a stored answer" | src/notif_agent/evaluate.py:1 | live Eval: 56
- "Lists the runbook files and the three tools offered over MCP" | src/notif_agent/api.py:178 | live Call tools/list returned three
- "Each delivery attempt has 13 fields." | src/notif_agent/query.py:14 | counted COLUMNS
- "A scenario is 40 minutes of baseline and 20 of incident." | src/notif_agent/events.py:13 | read BASE_END and WINDOW_END
- "7 scenarios at 8 seeds each." | src/notif_agent/evaluate.py:1 | live Eval: 8 per scenario
- "Six have a fault in one value of one field." | src/notif_agent/events.py:52 | read the seven scenarios: false-alarm has no dimension

## Not run
- `./run.sh setup` stops on this machine, which lacks the Python venv module; the environment was made with `uv venv --seed`, then the same install ran. Test and serve ran as printed.
- A model gateway was tried only on the live address.

## Pictures
pending

## Unsure
none
