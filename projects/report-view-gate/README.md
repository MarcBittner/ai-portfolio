# Report view gate

Live: https://report-view-gate.demo.tanglement.ai (the guided tour takes five steps)

An AI agent proposes a change to the SQL view behind a client marketing dashboard. The change runs on a private copy of the data, is compared with the source rows, and only a person can publish it, after every check passed. A published change can be rolled back. All clients and figures are made up.

- Checks: the columns the front end reads, one row per day, client and channel, no day lost, spend and conversions equal to the source, every feed up to date.
- Four proposals: three break something in a way that reads fine in review (a label join, `JOIN` for `LEFT JOIN`, a renamed column), one is good.
- You can edit the SQL. It runs read-only, with limits on work, size and rows (`tests/escape_check.py`).
- For Claude Code: `.claude/skills/check-report-view` runs the same checks from the command line before a change is proposed.
- FastAPI, SQL (SQLite in this demo) and Vue 3. No model is called; the proposals are written in advance. Nothing is stored on the server.

Run: `PYTHONPATH=src uvicorn viewgate.api:app --port 8080`. Check one file: `PYTHONPATH=src python3 -m viewgate change.sql`. Test: `pip install -e '.[dev]' && pytest -q`.
