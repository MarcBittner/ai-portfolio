# Control Proof Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://control-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company can pass its paperwork review while a former employee's token still copies client data.
This app is for the one person who runs security compliance there. It tests six ISO 27001
and ISO 42001 controls against real exports, and shows which ones hold before the auditor arrives.

**Live demo: [control-proof-desk-demo.tanglement.dev](https://control-proof-desk-demo.tanglement.dev)**

All people, companies, systems and AI agents are invented.

![Six controls called effective on paper, and what the records show for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/control-proof-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The register calls 6 of 6 controls effective, and the records prove 0. The top finding is a token used 18 days after its owner left, although the offboarding ticket is closed. Each fact links to its file and line: press the link beside "Last used" to read it.
2. Press **Send to counsel**. This also orders the fix. This finding cannot be accepted, and the screen says why. Then open the team wiki finding. It scores 6, so you may give a **Reason** and press **Accept the risk**.
3. Press **Load Friday's export**. Five findings are fixed and proven. The token's new ticket is closed too, but the token still works, so it reads **Overdue, still failing**. The reporting account has vanished from the export and reads **Not proven**.
4. Press **Load next Monday's export**. The token is disabled now, but the control reads **Works now, failed before**. Write what let it happen and press **Record the cause**.
5. Open **Leadership brief** for the page that goes to counsel and the president.

## Screens

| Screen | What it does |
|---|---|
| Controls | The six controls on paper and in the records, the findings by risk, and your decision on each |
| Leadership brief | Decisions needed, overdue fixes, accepted risks and audit readiness in plain language |
| Records | The seven CSV exports. Edit, paste or open your own, then run the tests again |

## Why it is built this way

- **A closed ticket is not proof.** A finding counts as fixed only when a newer export passes the test. The desk trusts the export: it cannot see a system that was left out of it.
- **A missing line is not proof either.** If the account or agent is gone from the newer export, the finding reads "Not proven", and its control does not read "Works". An agent outside the inventory has no approved tools to compare, so the tool check reads "Cannot tell".
- **Past failures stay on record.** A missed review or late closure asks for a cause, not a fix. It stays when a newer export no longer shows it, until you start over or close the tab.
- **Your authority has a limit.** Use after leaving goes to counsel. A score above your limit goes to leadership. An acceptance needs a reason, lasts at most 90 days, and ends early if the risk grows.
- **The audit date changes the advice.** The desk counts the days between the due date of the last fix and the audit, and warns below 30. That 30 is this tool's own rule.

![A finding whose ticket is closed while the export still shows the access open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/control-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Seven CSV exports] --> P[Parser: names file, line and fault]
  P --> T[Six control tests]
  T --> D[Decisions and limits]
  N[Newer export] --> P
  D --> C[Comparison: proven, not proven, still failing]
  C --> B[Leadership brief and evidence record]
  S[FastAPI] -->|page files only| P
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript and React 18, built with Vite. The parser and the tests run in the browser |
| Server | Python 3.11 and FastAPI. It serves the built files and `/health` |
| Data | CSV text in the browser tab, no database |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
docker build -t control-proof-desk .
docker run -p 8080:8080 control-proof-desk
```

Without Docker:

```bash
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn proofdesk.main:app --port 8080
```

## Technical details

- **Privacy:** records stay in the browser tab's session storage. The server has no upload route, and its content policy sets `connect-src 'none'`. No model is used.
- **Matching:** accounts are matched to HR by email address, former addresses included. A rehired person is not a leaver. An open account whose address belongs to a leaver and a colleague becomes a finding.
- **Risk score:** likelihood times impact, from 2 to 25. Each score shows its parts.
- **Evidence record:** open a control and press **Show evidence record** for the rule, the population, the exceptions and the SHA-256 of each file.
- **Tests:** the expected results were worked out by hand.
- **Limits:** 20,000 rows per file and 5 MB per opened file. Times without a zone are read as UTC.
- **Not kept:** the desk has no database and no log of its own decisions. Copy the brief before you close the tab.
- **Not included:** connections to live systems, vendor reviews, training, and the other controls of both standards. The control references are a short mapping.
