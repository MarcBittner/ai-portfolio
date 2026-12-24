# Release check for a shared Salesforce org

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-org-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Lightning Web Components](https://img.shields.io/badge/Lightning_Web_Components-00A1E0)](https://lwc.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Several teams change one production Salesforce org. Each change works alone, then they meet on the same record and a save fails or a value is silently overwritten. This app runs sample saves through all the changes together, says which may ship, and tries fixes.

**Live demo: [shared-org-release-check-demo.tanglement.dev](https://shared-org-release-check-demo.tanglement.dev)**

All teams, records and metadata are invented.

![Release queue with a refused save traced in order of execution](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-org-release-check/docs/screenshot.png)

## Try it

1. The page opens on **Do not deploy these 4 change sets**. Press **Monitoring feed opens a safety alert case**. The trace shows a Safety trigger setting Priority to High and a Data Quality rule refusing the save.
2. Press **Apply fix** under **Fixes tried against every save**. The integration profile gets a custom permission that skips the rule, and both integration saves pass.
3. Press **Agent logs a safety hazard from an email**. Nothing errors, but a Help Desk flow changes Priority from High to Medium. Press **Apply fix**.
4. Under **Platform standards on what this release brings**, press **Apply fix** on the Reporting row. The banner reads **Safe to deploy: 4 change sets**.
5. Press **Write release decision** for the record of what was checked. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Release queue | Includes or drops each change set, shows its own test run alone, and marks what **Must ship** |
| Saves that have to behave | Production behaviour and each team's test, today and with this release |
| Order of execution | Every component that touched the save, what it changed, and where it stopped |
| Platform standards | Checks on the incoming metadata, each set to block, warn or off |
| Release decision | A Markdown record you can read and download |
| Check your own metadata | Add a change set, edit any file, or edit the saves |

## Why it is built this way

- **The combination is what gets tested.** Every subset of the queue is run. A failure names the smallest set of changes that causes it, so two teams know they have to talk.
- **The advice is the largest safe release.** It has no failing save and no blocking finding. It keeps as many **Must ship** sets as it can, then as many sets as it can, then those higher in the queue.
- **A fix must prove itself.** Each edit is applied to a copy and every save is run again. It is offered only if it repairs the failure and breaks nothing, with its cost stated.
- **It will not guess.** Apex that calls a class, a flow with a loop or an unknown formula function gives **Cannot prove**, never a pass. Two triggers whose order changes the result give the same.
- **Language rules are kept.** Apex compares strings without regard to case, formulas do not, and an after-save update runs triggers and validation rules again.

![A silent overwrite traced, with the fix and its cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-org-release-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Metadata files: production and change sets] --> P[Parsers: Apex, flow, rule, permission set]
  P --> S[Order of execution]
  P --> C[Standards checks]
  S --> A[Combinations, causes, fixes]
  C --> A
  A --> U[Lightning Web Components]
  H[FastAPI: built files and health] --> U
```

## Stack

| Layer | Choice |
|---|---|
| Interface | Lightning Web Components (open source `lwc`), built with Rollup |
| Engine | TypeScript, running in the browser; `fast-xml-parser` for metadata |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Node 22 and Python 3.11 or later. Run from this folder.

```bash
(cd web && npm ci && npm test && npm run build)
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && pytest -q
uvicorn orgrelease.main:app --app-dir src --port 8080
```

Or with Docker: `docker build -t org-check . && docker run -p 8080:8080 org-check`.

## Technical details

- **Privacy:** the check runs in your browser. Uploaded and pasted files are never sent to the server, and a reload forgets them. The server has no write endpoints.
- **Order used:** before-save flows, before triggers, validation rules, after triggers, after-save flows. A second save follows an after-save update.
- **Apex that runs:** loops over `Trigger.new`, `if` and `else`, field assignments, `addError`, `String.isBlank` and `Trigger.oldMap`.
- **Flows that run:** record-triggered flows with entry filters, decisions, assignments, updates to the same record and custom errors.
- **Limits:** 10 change sets, 40 files each, 100 KB a file. Triggers and flows that run on delete are ignored.
- **Data:** five saves on the Case object, and four small change sets in `web/sample`.
- **Not included:** a connection to a real org, deployment, workflow rules, assignment rules, duplicate rules, required fields and layout rules, sharing evaluation, Lightning components or Aura in a change set, and checks for missing dependencies. A validation deploy and Apex tests are still needed.
