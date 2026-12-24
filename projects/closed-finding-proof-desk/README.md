# Which closed security findings are really fixed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://closed-finding-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Vulnerability managers must say how many serious flaws were fixed on time.
The ticket system counts "Closed" as fixed. This app checks each closure against scans,
retests and exceptions, shows the number that holds up, and lists what to reopen.

**Live demo: [closed-finding-proof-desk-demo.tanglement.dev](https://closed-finding-proof-desk-demo.tanglement.dev)**

All teams, assets, tickets and vulnerability ids are invented.

![The tracker says 88 percent, the evidence shows 32 percent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closed-finding-proof-desk/docs/screenshot.png)

## Try it

1. Open the page. **Ticket tracker says** 88%. **Evidence shows** 32%. **Why the two numbers differ** names the tickets.
2. Under **To act on this week**, press **Remote code execution in edge gateway**. The badge says **No proof**: every scan since the closure failed to log in.
3. Press **Add this week's rescan**. The evidence figure moves to 50%. Three closures are proven, one is confirmed not real. The gateway flaw is **Still there**, and a "retired" server still answers a scan.
4. Press **Write Monday note**. It gives the number to report, who must do what, and whether a model or the rules wrote it.
5. Leave the rescan in. Under **Your rules**, set **Count** to **All severities**. The tracker figure reads 91% and the evidence figure 61%.

**Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| The two figures | On-time rate by ticket, and by evidence |
| Why the two numbers differ | Five corrections, each with its tickets |
| To act on this week | Each finding with its reason, next step and dated timeline |
| Order this proof first | Scans, retests and records that settle unproven closures, known exploited first |
| Who to talk to | Counts by team |
| Your rules | Count, report date, deadline days and longest exception |
| Check your own exports | Paste or upload five CSV files; bad rows are named by line |

## Why it is built this way

- **A closed ticket is a claim, not proof.** A host flaw needs a clean scan that logged in, a network flaw any clean scan, a bounty or pen test finding a passed retest. The proof must be newer than the last sighting. Limit: it trusts the scan rows it is given.
- **A new ticket does not restart the clock.** One asset and one vulnerability is one finding, dated from first sight. The higher of ticket and scanner severity sets the deadline. Limit: a flaw that came back keeps its old date.
- **An exception counts only while it holds.** It needs the right approver, a compensating control where the risk is high, and a valid end date. Limit: the app sees that a control is named, not that it works.
- **Every lost point has a name.** Five corrections run in a fixed order, each with the tickets it moved. Limit: the screen lists eight per step and counts the rest.
- **A model cannot change the figure.** Code writes the first line of the note. A draft is refused if it leaves out a listed ticket to reopen, adds a ticket id or a new number in digits, gives a percentage, or says something is fixed. Limit: these are word checks, so read it before sending.

![After the rescan: the figure is 50 percent and the gateway flaw is still there](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closed-finding-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen] -->|five CSV exports and rules| A[FastAPI]
  A --> P[Row checks] --> E[Evidence rules]
  E --> B
  E --> N[Monday note]
  N -.optional.-> M[Chat model]
  M --> C[Draft checks] --> B
  N --> T[Rule-based template] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Storage | None. Each request carries its own data |
| Model | Optional, called at `/v1/chat/completions` |
| Tests | pytest with cases worked out by hand, Vitest for screen logic |

## Run it

Needs Docker.

```bash
docker build -t closed-finding-proof-desk .
docker run -p 8080:8080 closed-finding-proof-desk   # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to let a model draft the note. The app calls it without a key or model name, so the gateway must supply both.

## Technical details

- **Privacy:** nothing you send is stored. With a model set, a note sends it ticket ids, asset names, team names and reasons.
- **Limits:** each file holds up to 2,000 rows and 300 KB, and a request up to 2 MB.
- **Data:** the sample is fixed and dated 2026-12-21.
- **What counts as on time:** a fix closed by its due date stays on time when the proof arrives later. If it was seen again after closure, the date of the later proof counts. Before its due date, a finding counts only if its closure holds.
- **Not included:** scanner or ticket system connectors, and sign-in. A scan row is read as a full scan of that asset. Assets are matched by exact name. PCI scope is shown but has no deadline of its own. The default days are examples, not a standard.

```bash
pip install -e ".[dev]" && ruff check src tests && pytest -q
cd web && npm ci && npm run build && npm test
```
