# Which closed security findings are really fixed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://closed-finding-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Whoever runs vulnerability management has to say how many serious flaws were fixed on time.
The ticket system counts "Closed" as fixed. This app checks each closure against scans and
retests, shows the number that holds up, and lists what to reopen.

**Live demo: [closed-finding-proof-desk-demo.tanglement.dev](https://closed-finding-proof-desk-demo.tanglement.dev)**

All teams, assets, tickets and vulnerability ids are invented.

![The tracker says 88 percent, the evidence shows 32 percent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closed-finding-proof-desk/docs/screenshot.png)

## Try it

1. Open the page. **Ticket tracker says** 88%. **Evidence shows** 32%. **Why the two numbers differ** names the tickets behind each drop.
2. Under **To act on this week**, press **Remote code execution in edge gateway**. It was closed, but every later scan failed to log in, so nothing shows it was fixed.
3. Press **Add this week's rescan**. The evidence figure moves to 50%. Three closures are now proven and one is confirmed not real. That gateway flaw is **Still there**, and a "retired" server still answers.
4. Press **Write Monday note**. You get the number to report and who must do what. The screen says who wrote it: a model or the rules.
5. Under **Your rules**, set **Count** to **All severities**. The tracker figure reads 91% and the evidence figure 61%.

**Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| The two figures | On-time rate as the tracker counts it, and as the evidence supports it |
| Why the two numbers differ | Five corrections applied one at a time, each with its tickets |
| To act on this week | Each finding with the reason, the next step and a dated evidence timeline |
| Order this proof first | The scans, retests and records that would settle unproven closures, exploited flaws first |
| Who to talk to | Reopen, past due, unproven and late counts by team |
| Your rules | Report date, severity scope, deadline days and longest exception |
| Check your own exports | Paste or upload five CSV files; bad rows are named by file and line |

## Why it is built this way

- **A closed ticket is a claim, not proof.** A host flaw needs a later scan that logged in and did not find it. A network flaw needs any later scan that did not find it. A bounty or pen test finding needs a passed retest.
- **A new ticket does not restart the clock.** One asset and one vulnerability is one finding, dated from the first sighting. The scanner's severity sets the deadline, even if the ticket says lower.
- **An exception counts only while it holds.** It needs the right approver, a compensating control where the risk is high, an end date inside the limit, and not to have expired.
- **Every lost point has a name.** The corrections are applied in a fixed order, so the gap between the figures is a list of tickets you can open.
- **A model cannot change the figure.** Code writes the first line of the note. A model draft is refused if it drops a ticket to reopen, adds a ticket or number, gives a percentage, or claims something is fixed.

![The timeline of a finding that was closed but is still there](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closed-finding-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen] -->|five CSV exports and rules| A[FastAPI]
  A --> P[Row checks] --> E[Evidence rules]
  E --> B
  E --> N[Monday note]
  N -.optional.-> M[OpenAI-compatible model]
  M --> C[Draft checks] --> B
  N --> T[Rule-based template] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Storage | None. Each request carries its own data |
| Model | Optional, any OpenAI-compatible endpoint |
| Tests | pytest with cases worked out by hand, Vitest for screen logic |

## Run it

Needs Docker.

```bash
docker build -t closed-finding-proof-desk .
docker run -p 8080:8080 closed-finding-proof-desk   # then open http://localhost:8080
```

Add `-e LLM_GATEWAY_URL=https://your-gateway` to let a model draft the note. The app calls `/v1/chat/completions` under that address, without a key.

## Technical details

- **Privacy:** nothing you send is stored. With a model configured, writing a note sends it ticket ids, asset names, team names and reasons.
- **Limits:** each file holds up to 2,000 rows and 300 KB, and a request up to 2 MB.
- **Data:** the sample is fixed and dated 2026-12-21, so the figures do not drift.
- **What counts as on time:** a fix closed by its due date stays on time when the proof arrives later. If it was seen again after closure, the date of the later proof counts.
- **Tests:** `pip install -e ".[dev]" && ruff check src tests && pytest -q`, then `cd web && npm ci && npm run build && npm test`.
- **Not included:** scanner or ticket system connectors, and sign-in. A scan row is read as having run every check on that asset, so trim partial scans before loading. Assets are matched by exact name. PCI scope is shown but has no separate deadline. The default deadline days are examples, not a standard.
