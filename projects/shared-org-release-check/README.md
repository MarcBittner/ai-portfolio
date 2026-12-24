# Release check for a shared Salesforce org

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-org-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Lightning Web Components](https://img.shields.io/badge/Lightning_Web_Components-00A1E0)](https://lwc.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Several teams change one production Salesforce org. Each change works alone, then they meet on one record: a save fails or a value is silently overwritten. This app is for the person who approves the release. It runs sample saves through all the changes, says which may go, and tries fixes.

**Live demo: [shared-org-release-check-demo.tanglement.dev](https://shared-org-release-check-demo.tanglement.dev)**

All teams, records and metadata are invented.

![Release queue beside a refused save, traced in order of execution](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-org-release-check/docs/screenshot.png)

## Try it

1. The page opens on **Do not deploy these** 4 change sets. Press **Show what is wrong**. On **Monitoring feed opens a safety alert case**, a Safety trigger sets Priority to High, then a Data Quality rule refuses the save.
2. Press **Apply fix** under **Fixes tried against every save**. The Integration profile may now skip the rule. The banner drops from 3 failing saves to 1.
3. Press **Show what is wrong** again. This save gives no error, but a Help Desk flow changes Priority from High to Medium. Press **Apply fix**.
4. Under **Platform standards on what this release brings**, press **Apply fix** on the Reporting row. The banner reads **Ready for a validation deploy**.
5. Press **Write release decision**. The record lists the saves and the edits you applied.

## What it does

| Part | What it does |
|---|---|
| Release queue | Includes or drops each change set, shows its own test run alone, and marks what **Must ship** |
| Saves that have to behave | Production behaviour and team tests, today and with this release |
| Order of execution | The triggers, flows and rules that ran for the save, what each changed, and which refused it |
| Platform standards | Checks on the incoming metadata, each set to Blocks, Warns or Off |
| Release decision | A Markdown record to read and download, with the edits the decision depends on |
| Check your own metadata | Add a change set, edit any file, or edit the saves |

## Why it is built this way

- **The combination is what gets tested.** Each subset of the queue is run, up to 10 change sets. A failure names the smallest set of changes that causes it.
- **The advice is the largest release that passes.** **Must ship** sets count first, then the number of sets. It is only as good as the saves you list.
- **A fix must prove itself.** Each edit is applied to a copy and the listed saves are run again. It is offered only if it repairs the failure and breaks no other listed save. Three problems have a fix: a refusing rule, an overwriting flow and org-wide access.
- **What it cannot run is not a pass.** Apex that calls a class, a flow with a loop or an unknown formula function gives **Cannot prove**. So do two triggers whose order matters. A trigger, flow or rule that no listed save runs holds back the green light.
- **Language rules are kept, for the part it runs.** Apex compares strings without regard to case, formulas do not, and an after-save update runs triggers and rules again.

![The same release after three fixes, with the decision record and the edits it depends on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-org-release-check/docs/detail.png)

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
| Tests | Vitest, pytest |

## Run it

Needs Node 22 and Python 3.11. Run from this folder.

```bash
cd web && npm ci && npm test && npm run build && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && pytest -q
uvicorn orgrelease.main:app --app-dir src --port 8080
```

Or with Docker: `docker build -t org-check . && docker run -p 8080:8080 org-check`.

## Technical details

- **Privacy:** the check runs in your browser. Uploaded and pasted files are not sent to the server, and a reload forgets them.
- **Order used:** before-save flows, before triggers, validation rules, after triggers, after-save flows. An after-save update starts a second save; a third is not proved.
- **Apex that runs:** loops over `Trigger.new`, `if` and `else`, field assignments, `addError`, `String.isBlank` and `Trigger.oldMap`.
- **Flows that run:** record-triggered flows with entry filters, decisions, assignments, updates to the same record and custom errors.
- **Limits:** 10 change sets, 40 files each, 100 KB a file. Triggers and flows that run on delete are not run. With more than four unordered triggers or flows, not every order is tried.
- **Data:** five saves on the Case object, and four change sets in `web/sample`.
- **Not included:** a connection to a real org, deployment, workflow rules, assignment rules, duplicate rules, field defaults, required fields and layout rules, sharing, Lightning components in a change set, and missing dependencies. A validation deploy and Apex tests are still needed.
