# Claims

- "Order and decisions come from rules." | src/procloop/ir.py:88 | live: model labelled 8 of 8 steps, still 8 tasks and 2 decisions
- "The model's summary and reasons get a digit check." | src/procloop/api.py:104 | read in code; a live summary with a wrong order was kept
- "A person decides each change." | src/procloop/api.py:133 | live: approve changed the figures, reject left them
- "Nothing applies before Approve." | src/procloop/api.py:135 | live: audit trail showed two timed entries
- "The miner reads only the log." | src/procloop/sim.py:110 | live: mined 600 cases; tests passed
- "Mean cycle time goes from 528 to 414.2 minutes." | src/procloop/improve.py:85 | live: approved the completeness check
- "Press 2 · Improve from the log, then Load and mine the log." | src/procloop/static/index.html:45 | live: done
- "Press 3 · Eval and gate, then Run eval." | src/procloop/evals.py:30 | live: PASS, then FAIL with the parser broken

## Not run
No Try it step was skipped. The Run it block was run in a fresh copy with the virtual environment made by uv, because this machine has no ensurepip.

## Pictures
Pending.

## Unsure
None.
