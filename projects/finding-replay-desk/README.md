# Finding replay desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://finding-replay-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security engineer often gets the same flaw from several tools, mixed in with noise. This app
merges the reports on one pull request, runs attacks to test four of the flaws,
shows the fix, and reads "merge blocked" while a flaw of medium severity or higher still works.

**Live demo: [finding-replay-desk.demo.tanglement.ai](https://finding-replay-desk.demo.tanglement.ai)**

The service, the reports and the access log are invented.

![Triage queue with a replayed SQL injection](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/finding-replay-desk/docs/main.webp)

## Try it

1. Open the page. The **CI security check** panel reads "merge blocked", and the **Triage queue** shows 8 reports merged into 6 findings.
2. Click **SQL injection in attendee search**. Under **Replay**, the search text returns a registrant from another event.
3. Press **Apply fix and replay**. The verdict changes to "fixed" and the same search returns an empty list.
4. Press **Draft Jira ticket**. The ticket text, priority in its title and days until due appear. Nothing is sent.
5. Press **Apply all fixes**. The check reads "passed". **Reset** starts over.

## What it does

| Part | What it does |
|---|---|
| CI security check | Reads "merge blocked" or "passed" for the pull request |
| Triage queue | One row per flaw, with the reporting tools, severity and verdict |
| Finding detail | Reports, the verdict and its evidence, code where there is one, and a suggested fix or triage decision |
| Ticket draft | A ticket draft with a number of days until due, based on severity |
| Access log search | A sample day of requests, marked where one matches a finding's attack pattern |

## Why it is built this way

- **A code flaw is confirmed by running the attack.** For SQL injection, the open record, path traversal and script injection, a fixed attack input is sent to the handler function, and the verdict follows from what it returns. The limit: one input per flaw, called directly rather than over HTTP, and the script is checked as text, not run in a browser.
- **A fix is also checked with a normal request.** After the attack fails, a normal request is sent too. If its check fails, the verdict is "broken fix". The limit: one request per flaw, and some checks read only part of the answer, so a partly wrong fix can pass.
- **Noise stays in the queue, marked down with a reason.** The MD5 report reads "false positive" and the dependency report "not reachable", both at low severity. The limit: the desk does not trace source code for these. The MD5 verdict is written in the code, and the dependency verdict reads a written list of calls.
- **One flaw from several tools is one row.** The code scanner and vulnerability scanner reports for one flaw share a key, so the detail lists both under one title. The limit: the key is part of the invented data. The desk does not work out that two reports match.

![The same finding after the fix, with a ticket draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/finding-replay-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[core.py: merge, replay, gate, ticket]
  D[data.py: sample reports and log] --> C
  C --> T[target.py: handlers before and after the fix]
  T --> S[(SQLite in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One static HTML file with its own script, no build step |
| Data | SQLite in memory, plus a small in-memory file table |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/finding-replay-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn replaydesk.api:app
```

Then open http://localhost:8000. The API documentation is at `/docs`.

## Technical details

- **State:** the browser page holds the set of applied fixes, so reloading the page starts over. The server has no database file and no sign-in.
- **The code under test:** `target.py` holds handlers for a small event registration service. The four flawed ones are deliberately vulnerable, each with a fixed twin, and they touch only sample data in memory. The page shows the source in use and, before a fix, the replacement.
- **The gate:** a finding blocks when its replay says "confirmed" or "broken fix" and its severity is medium or higher. The severity is the highest one among its reports, lowered to low for a false positive or an unreachable dependency.
- **Where it acts:** the app shows the gate result. It does not connect to a CI system, so it cannot stop a real merge.
- **Tickets:** due in 2, 7, 30 or 90 days, by severity. When log lines match, the ticket lists them and asks you to check for an incident.
- **Log search:** each attack pattern is a regular expression run on the decoded request line.
- **Data:** the scanner, bounty, dependency and log inputs are invented samples in `data.py`.
- **Tests:** pytest covers each attack before and after its fix, a fix that breaks a feature, report merging, the gate, log search and tickets.
- **Not included:** no connection to real scanners or a ticket system, and no model is called.
