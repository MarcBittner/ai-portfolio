# Stale Guide Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stale-guide-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

When a Power Apps application changes, its user guides go wrong unnoticed, and staff follow a
step or a dollar limit that no longer exists. For the writer who keeps those guides, this app
reads the solution files before and after a release, tests the guides against them, and shows
which sentences are now false, with the file and line that prove it.

**Live demo: [stale-guide-finder-demo.tanglement.dev](https://stale-guide-finder-demo.tanglement.dev)**

The agency, the procurement app and the guides are invented.

![A procedure with its false sentences marked, next to the source lines that changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stale-guide-finder/docs/screenshot.png)

## Try it

1. The app opens on **SOP: Purchase Request Approval**. Select "The Procurement Director approves requests of more than $100,000." The flow now includes exactly $100,000, so it is false. Press **Use this wording**.
2. Press **Use all suggestions**, then **Approve guide**. Approval is refused: one sentence is on hold.
3. Select the sentence marked **On hold**. The app's screen says $10,000 and the flow uses $15,000. Press **Developer says the flow is right**, then **Use this wording**, then **Approve guide**.
4. Press **Load hotfix 1.8.1**. The supervisor's time limit changed again, so the approved guide is open again, now due Jan. 28.
5. Press **Download tracked changes** for a Word file a reviewer can accept or reject.

## Screens

| Screen | What it does |
|---|---|
| Guides | The guides with accuracy and due date, the false sentences, the proof, and corrected wording |
| What shipped | What changed in the files, layout aside, and whether the change notice mentioned it |
| Release note | A note for staff written from the changes, with a Word download |
| Files and settings | Your own solution exports and guides, an editor for the live files, dates and the standard |

## Why it is built this way

- **A sentence marked False names its rule.** The file and line are shown next to it. If two rules use the same amount and the text does not say which, the sentence is marked **Check by hand**. The limit: wording the patterns do not know stays unmarked.
- **The edge of a limit is tested.** "More than" and "or more" differ for one amount, so the operator in the flow is compared with the words. The limit: a sentence about the other side of the amount goes to a person.
- **A release that contradicts itself is not documented.** Amounts and times shown on the app's screens are tested against the flows. Where they disagree, the sentence is held, a question for the developer is ready to copy, and the release note states no value. The limit: it finds no other contradictions.
- **A percentage cannot hide a wrong rule.** One outdated button name in 40 sentences passes a 95 percent standard. One wrong limit, approver, time limit, permission or required field blocks approval at any score, until it is corrected or a person records why the tool is wrong.
- **Suggestions are tested too.** A suggested wording is offered only if it passes the same test. The limit: the test covers the facts it knows, not the whole meaning.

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
cd web
npm ci
npm run build
npm test
cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn staleguide.main:app --port 8080
```

Or `docker build -t stale-guide-finder . && docker run -p 8080:8080 stale-guide-finder`.

## Technical details

- **Input:** an unmanaged solution export works as it is. The app reads `*.pa.yaml` inside the `.msapp`, flow definitions in `Workflows`, and roles in `customizations.xml`. Apps saved without `pa.yaml` source are refused.
- **Privacy:** the server stores nothing. The work lives in the browser tab, so visitors do not see each other and a server restart does not lose it.
- **Unreadable files:** a broken file stops the check and is named. A part missing from an export counts as unchanged.
- **Due dates:** five business days after approval, without weekends and federal holidays.
- **Hand checks:** they need a note and count for one release.
- **Limits:** sentences are matched with patterns for English, not understood. Sentences that say who does not approve go to a person. So do changed formulas. A version may hold 1 MB of source text, and a check stops after 20 seconds.
- **Word files:** tracked changes cover text, headings, lists and bold. Images and page design are lost.
- **Tests:** the expected verdict of each testable sentence in the six sample guides was worked out by hand. No language model is used.
- **Not included:** sign-in, a connection to a live environment, and accessibility checks.
