# Claims and how each was checked

- "Open the page. The first incident is investigated as you watch. Click the first evidence link under the verdict to jump to that log line." | src/awstriage/static/index.html:90 | live page in Chromium: line 15 highlighted
- "Under **Proposed changes**, the option that opens the database to 0.0.0.0/0 is blocked." | src/awstriage/changes.py:17 | live page: Approve disabled on option two
- "Pick **healthy**. Six explanations are rejected, the verdict is no fault and no change is proposed." | src/awstriage/agent.py:34 | live page: 6 tested, 6 rejected
- "Scores the investigator on 70 generated cases" | src/awstriage/evaluate.py:43 | awstriage.evaluate: 70 cases PASS
- "Offers the six checks, the raw evidence and a control lookup to other tools" | src/awstriage/mcp.py:16 | live page MCP tab
- "Code decides the cause." | src/awstriage/agent.py:34 | pytest (111 passed)
- "Six parsers each test one explanation, and the first one the evidence supports is named." | src/awstriage/agent.py:34 | read the code
- "The model only rewrites the summary." | src/awstriage/drafts.py:73 | live page: model text shown with its check result
- "Its text is dropped if it has digits 0 to 9 not found in the facts, title or incident id, or lacks the resource name." | src/awstriage/drafts.py:59 | pytest tests/test_mcp_drafts.py
- "Some risky fixes are blocked by rules." | src/awstriage/changes.py:14 | pytest tests/test_changes.py
- "The server refuses to apply an action that is not approved." | src/awstriage/changes.py:147 | pytest tests/test_changes.py
- "No listed tool changes anything." | src/awstriage/mcp.py:16 | tools/list on the live page
- "**Incidents:** seven kinds, six with one injected fault and one healthy." | src/awstriage/fixtures.py:14 | read the code
- "**Eval:** 10 seeds of each kind give 70 cases, with 8 measures and a pass mark of 0.95." | src/awstriage/evaluate.py:13 | awstriage.evaluate
- "**State:** the approval records live in memory, for up to 200 sessions." | src/awstriage/api.py:43 | read the code

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, clicked through in a headless browser.
- All Try it steps were run on the live address. The uvicorn command and the Dockerfile were not run. venv, install, pytest and the eval were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
