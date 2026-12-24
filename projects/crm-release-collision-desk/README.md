# CRM Release Collision Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://crm-release-collision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Two Salesforce admins finish six changes in one week. Each works alone, and together they stop a
client letter, bend a report and undo each other. This desk shows the team's manager what would
break, and which set of changes is safe and fits the hours left.

**Live demo: [crm-release-collision-desk-demo.tanglement.dev](https://crm-release-collision-desk-demo.tanglement.dev)**

The insurance brokerage, its admins, clients and renewals are invented.

![Six requests, and the six things they would break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crm-release-collision-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. All six changes are ticked and the page says **do not release**. The first problem is open: renaming a stage stops the renewal letter for 20 clients, and no error is shown. **Today** and **After this release** list what happens to one renewal.
2. Open the problem that ends in **never agree**. Two automations set the same priority back and forth. **Combine CR-103 and CR-104 into one file** ends it: the second file had wiped out the new limit in the first.
3. Press **Find the best release that fits**. Three changes stay in, with two small file fixes. Each change left out has its reason, such as "Tobias would need 5.5 hours and has 5."
4. Under **Hours until Thursday**, give Tobias 6 hours and press the button again. A fourth change goes in, with the two versions of one flow combined.
5. Untick **High priority from $40,000 instead of $50,000**. The loop is back. The button **Release it together with** CR-103 solves it.

## What it does

| Part | What it does |
|---|---|
| Requests for Thursday | Ticks changes in or out, with the hours each one takes and saves a week |
| Hours until Thursday | Adds up work and fixes per admin |
| Problems | The file, the renewals behind it, one renewal before and after, and a fix if there is one |
| What users will notice next week | Differences to compare with the request |
| Release note for the team | A text to copy, with why the rest waits |
| The files behind it, or your own | Edit or add files, renewals and events |

## Why it is built this way

- **The flows are run, not guessed at.** `simulate.py` takes next week's events through before-save flows, validation rules, after-save flows and cloud flows. Then it compares with today. Limit: it runs a subset of flow steps, on one object, for the events in the file.
- **Quiet faults come first.** A condition that looks for a renamed value does not fail, it just stops being true. These come first. Limit: it finds values in conditions, not in free text.
- **An unread file blocks the all-clear.** A file with an unknown step is listed under "Not checked", and the release is not cleared. The same goes for an empty week or an event that already fails today. Limit: it knows only the files it is given.
- **A fix is shown as a change in the file.** It swaps a renamed value, drops a deleted column from a report, or combines two versions of a flow. Limit: when both changed the same place, a person has to do it.
- **The best release is searched, not scored.** `best` tries the sets of changes, applies the fixes, and keeps the one that saves the most hours with nothing broken and nobody over their hours. Limit: the savings are the numbers you type in.

![The best release with its fixes, and what waits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crm-release-collision-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files, ticks, hours] --> A[FastAPI]
  A --> R[release.py: put changes together]
  R --> P[artefacts.py: flow XML, flow JSON, TMDL]
  P --> S[simulate.py: next week's events]
  S --> C[Compare with today]
  C --> R
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and simulation | Python 3.11, no rule library |
| API | FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/crm-release-collision-desk
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn releasedesk.main:app --port 8080
```

## Technical details

- **Privacy:** the browser tab holds the work in `sessionStorage` and sends it with each request. The server drops the files after each answer, so a restart loses nothing.
- **What it reads:** custom fields, validation rules and record-triggered flows in Salesforce source format, Power Automate definitions as `.json`, and Power BI tables as `.tmdl`.
- **What it runs:** decisions, assignments, record updates, task creation and email in Salesforce. Conditions, email and record updates in Power Automate. A loop is called after 8 rounds. Replacing a picklist value on all records starts no flow here, though a mass update can in a real org.
- **Reports:** a measure is recalculated when it is a sum or a count with one filter. Others are only checked for missing fields and values.
- **Limits:** 8 changes, 150 files, 300 records and one event for each record.
- **Tests:** the expected letters, premiums and loops were counted by hand from the sample files.
- **Not included:** a connection to a real org, deployment, permissions, Apex, and sign-in.
