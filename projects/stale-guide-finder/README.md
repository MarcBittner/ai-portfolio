# Stale Guide Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stale-guide-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

When a Power Apps application changes, its user guides go wrong without anyone noticing, and
staff follow a step or a dollar limit that no longer exists. This app reads the solution files
before and after a release, tests each sentence of each guide against them, and shows which
are now false, with the file and line that prove it.

**Live demo: [stale-guide-finder-demo.tanglement.dev](https://stale-guide-finder-demo.tanglement.dev)**

The agency, the procurement app and the guides are invented.

![A procedure with its false sentences marked, next to the source lines that changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stale-guide-finder/docs/screenshot.png)

## Try it

1. The app opens on **SOP: Purchase Request Approval**. Select "The Procurement Director approves requests of more than $100,000." The amount did not change. The flow now includes exactly $100,000, so the sentence is false. Press **Use this wording**.
2. Press **Use all 3 suggestions**, then **Approve guide**. Approval is refused: one sentence is on hold.
3. Select the sentence marked **On hold**. The app's screen says $10,000 and the flow uses $15,000. Press **Developer says the flow is right**, then **Use this wording**, then **Approve guide**.
4. Press **Load hotfix 1.8.1**. The supervisor's time limit changed again, so the approved guide is open again with a new due date.
5. Press **Download tracked changes** for a Word file a reviewer can accept or reject.

## Screens

| Screen | What it does |
|---|---|
| Guides | Every guide with its accuracy and due date, each false sentence, the proof, and a corrected wording |
| What shipped | Every change found in the files, and whether the developers' change notice mentioned it |
| Release note | A note for staff written from the changes, with a Word download |
| Files and settings | Your own solution exports and guides, an editor for the live files, the dates and the accuracy standard |

## Why it is built this way

- **It says why, or it says nothing.** A sentence is false only when one rule can be named and its value differs. If two rules use the same amount, or a button name exists on two screens and the text does not say which, the sentence is marked **Check by hand**.
- **The edge of a limit is tested.** "More than $100,000" and "$100,000 or more" differ for one amount. The operator in the flow is compared with the words in the guide.
- **A release that contradicts itself is not documented.** Amounts and times shown on the app's screens are tested against the flows. Where they disagree, the sentence is held, a question for the developer is ready to copy, and the release note states no value.
- **A percentage cannot hide a wrong rule.** One outdated button name in 40 sentences passes a 95 percent standard. One wrong limit, approver, time limit, permission or required field blocks approval at any score.
- **Suggestions are tested too.** A suggested wording is offered only if it passes the same test. Your own wording is tested as you type.

![A sentence on hold because the screen and the flow disagree](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stale-guide-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  Z[Solution .zip, before and live] --> F[facts.py: screens, flows, roles]
  G[Guides: .docx, .md, .txt] --> C[claims.py: test each sentence]
  F --> C --> R[report.py: missing steps, due dates, approval]
  R <--> B[React screen, holds the work]
  R --> W[word.py: tracked changes, release note]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Screen | TypeScript, React 18, Vite |
| Word files | Read and written with the Python standard library |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
(cd web && npm ci && npm run build && npm test)
pip install -e ".[dev]"
pytest -q
python -m uvicorn staleguide.main:app --port 8080
```

Or `docker build -t stale-guide-finder . && docker run -p 8080:8080 stale-guide-finder`.

## Technical details

- **Input:** an unmanaged solution export works as it is. The app reads `*.pa.yaml` inside the `.msapp`, flow definitions in `Workflows`, and roles in `customizations.xml`. Apps saved without `pa.yaml` source are refused with a message.
- **Privacy:** the server stores nothing. The work lives in the browser tab and is sent with each check, so visitors never meet and a restart loses nothing.
- **Unreadable files:** a broken file stops the check and is named. An export without the app, flows or roles counts that part as unchanged, not deleted.
- **Due dates:** five business days after approval, without weekends and federal holidays.
- **Hand checks:** these need a note and count for one release only.
- **Limits:** sentences are matched with patterns for English, not understood. It checks names, amounts, times, approvers and their order, permissions and required fields. It does not judge which branch an amount leads to. Changed formulas are shown for a person to read. A version may hold 1 MB of source text.
- **Word files:** tracked changes cover text, headings, lists and bold. Images and page design are not kept.
- **Tests:** expected verdicts for every sentence of the six sample guides were worked out by hand. No language model is used.
- **Not included:** sign-in, a connection to a live environment, and accessibility checks of guides.
