# Claims

- "The agent being measured is rules, not a model." | src/lakehouse_agent/agent.py:35 | read classify and run: no model call
- "the figures and the gate come from code." | src/lakehouse_agent/evals.py:52 | pytest 8 passed; live gate
- "Questions run prepared SQL." | src/lakehouse_agent/genie.py:23 | live page: unrelated text refused; local: "my week had tickets" answered
- "A wrong close is counted apart from an escalation." | src/lakehouse_agent/agent.py:66 | live evaluation table
- "New words raise an alert without labelled answers." | src/lakehouse_agent/evals.py:42 | live page: drift alerts for weeks 5 and 6
- "Weeks 1 to 4 stay above the 85% floor." | src/lakehouse_agent/data.py:37 | live evaluation: 94, 90, 95, 90
- "Data: 241 tickets over six weeks, 90 invoices and 30 companies in the first batch." | src/lakehouse_agent/data.py:37 | live ingest of batch 1: 241, 90, 30
- "Alerts: weekly accuracy under 85%, wrong closes over 3% of tickets, or unseen words over 12%." | src/lakehouse_agent/evals.py:8 | read constants

## Not run

- `pip install` was run as `uv pip install -e ".[dev]"`.

## Pictures

Pending.

## Unsure

None.
