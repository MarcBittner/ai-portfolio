# Claims

- "Code picks the cause." | src/obs_agent/agent.py:91 | live app: cause, value and action came from the investigation while the model draft was rejected
- "A summary is checked before it is shown." | src/obs_agent/narrate.py:34 | live app showed a rejected draft and the built-in summary
- "It is rejected if it has no citation like [c1] or cites a missing cell that way." | src/obs_agent/narrate.py:34 | read the three branches; tests passed
- "A model query is checked against a column list." | src/obs_agent/query.py:31 | live Ask: a reply with a bad calc was replaced by the keyword translator
- "The fix waits for a click." | src/obs_agent/api.py:128 | live Approve: executed (simulated) with an audit entry
- "The incident about checkout errors is already selected." | src/obs_agent/static/index.html:115 | live app on load
- "Read the conclusion: one build of checkout explains 96% of the bad requests." | src/obs_agent/events.py:45 | live app
- "Six incidents, the query notebook, the hypothesis board, the conclusion and a question box" | src/obs_agent/events.py:45 | live app listed six
- "Scores the agent on 48 generated incidents with a stored answer" | src/obs_agent/evaluate.py:1 | live Eval: 48
- "Lists the runbook files and the three tools offered over MCP" | src/obs_agent/api.py:178 | live Call tools/list returned three
- "Each request record has 13 fields." | src/obs_agent/query.py:13 | counted COLUMNS
- "A scenario is 40 minutes of baseline and 20 of incident." | src/obs_agent/events.py:13 | read BASE_END and WINDOW_END
- "Five have a fault in one value of one field." | src/obs_agent/events.py:45 | read the six scenarios
- "6 scenarios at 8 seeds each." | src/obs_agent/evaluate.py:1 | live Eval: 8 per scenario

## Not run
- `./run.sh setup` stops on this machine, which lacks the Python venv module; the environment was made with `uv venv --seed`, then the same install ran. Test and serve ran as printed.
- A model gateway was tried only on the live address.

## Pictures
pending

## Unsure
none
