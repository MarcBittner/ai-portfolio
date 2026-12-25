# Claims

- "The model proposes, code decides." | src/fixagent/gate.py:41 | live run: model test rejected by "agrees with the written rule"; python -m fixagent.evaluate passed
- "A fix meets tests the model does not see." | src/fixagent/gate.py:68 | live planted patch wrong: blocked only by the held-out sweep
- "A rejected answer is shown, then replaced." | src/fixagent/agent.py:88 | live netting run showed the rejected model test, then the reference one
- "Money paths ask for two names." | src/fixagent/agent.py:105 | API: same name refused; "Priya B" and "x" accepted as other people
- "Model code is screened before it runs." | src/fixagent/sandbox.py:54 | live planted patch exfiltrate: "Import is not allowed"
- "Five small functions, each with a written rule. Four carry a planted bug." | src/fixagent/cases.py:26 | API run with model off on all five
- "Entries are chained by hash and live in memory, the last 500. Up to 200 runs are kept." | src/fixagent/ledger.py:18 | read
- "Holds the fix, with its diff, for one or two names." | src/fixagent/agent.py:105 | read

## Not run

- `uvicorn` from the Run it block: the API was driven with FastAPI's test client, and the steps on the live address.

## Pictures

- pending

## Unsure

- none
