# Provider SLA Dispute Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://provider-sla-dispute-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An outside IT provider sends a monthly report that says 96 % of tickets were solved in time, while
staff remember waiting for days. This app counts the month again from the ticket history and the
contract. It says which report to dispute, by which day, for how much, and how well the claim holds.

**Live demo: [provider-sla-dispute-desk-demo.tanglement.dev](https://provider-sla-dispute-desk-demo.tanglement.dev)**

All providers, tickets and contracts are invented.

![Three provider reports with the decision for each, and the reason for the first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-sla-dispute-desk/docs/screenshot.png)

## Try it

1. Read the first row. **Norvane Networks** reports 96.4 % on P2. The ticket history says 77.4 %. That is a $5,760 credit it did not offer, with three business days left to dispute.
2. In the ticket list, press **INC0041374**. Two bars show the same ticket: 3 h 30 min their way, 12 h 20 min by the contract. The caller answered at 11:40 and the ticket stayed on hold until 20:30.
3. Press **Give up ticket** on that row. The credit drops to $3,840, because P2 is now above 80 %. **If they push back** shows what is left after each further loss.
4. Press **Write the dispute notice**. The text asks for $3,840 and leaves out the ticket you gave up.
5. Press **Quillmere Rooms**. Its window has closed, so $740 is lost. Set **Review date** to 10 December 2026 and the advice turns into a dispute.

## What it does

| Part | What it does |
|---|---|
| Provider table | Reported and recounted result, credit offered and due, last day, decision |
| Decision | Dispute, correct in their favour, too late to claim, or accept, with the reason |
| Tickets | Every ticket where report and history disagree, with both clocks and the history rows |
| If they push back | The credit left after each lost ticket, and after each lost point of the contract |
| Service levels | The count per priority |
| Long waits that broke nobody's target | Tickets passed between teams while each kept its own time |
| Use your own files | Paste, edit or open a contract, a ticket history and a report |

## Why it is built this way

- **Every minute has a reason.** The app starts from the provider's way of counting and switches on one contract rule at a time. The minutes add up.
- **Pauses must be earned.** A hold for the caller pauses the clock from the question until the answer. A hold with no question, or for a reason the contract does not list, does not pause it.
- **It also finds errors against the provider.** Pellworth Endpoint offers $2,480 it does not owe, because its report counts 12 hours the customer's own team held a ticket. That correction cannot be switched off.
- **The weak spot is shown before the meeting.** For each number of lost tickets the app searches the combinations and shows the worst credit.
- **Missing evidence never becomes a claim.** A ticket with a broken or cut off history keeps the provider's figure and is listed as not judged.

![One ticket on both clocks, with the minutes that make the difference](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-sla-dispute-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI: page and /health] --> W
  subgraph W[Browser]
    C[Contract YAML] --> L[Read and check]
    H[Ticket history CSV] --> L
    R[Provider report CSV] --> L
    L --> K[Clock per ticket]
    K --> V[Count, credit, claim strength]
    V --> A[Advice and tickets]
    V --> N[Notice and evidence CSV]
  end
```

## Stack

| Layer | Choice |
|---|---|
| Review | TypeScript, in the browser |
| Screen | React 18, Vite |
| Contract file | YAML, read with the `yaml` package |
| Server | Python 3.11, FastAPI, uvicorn |
| Tests | Vitest, pytest |

## Run it

Needs Docker.

```bash
docker build -t provider-sla-dispute-desk .
docker run --rm -p 8080:8080 provider-sla-dispute-desk
```

Then open `http://localhost:8080`. For the tests, with Node 22 and Python 3.11:

```bash
(cd web && npm ci && npm test)
pip install -e ".[dev]" && pytest -q
```

## Technical details

- **Privacy:** files are read in the browser tab and never sent. The server has no route that takes them, and the page's security policy blocks requests to other addresses. **Reset sample data** clears them.
- **Time:** history times are read as UTC unless they carry an offset. Service hours, holidays and deadlines use the contract's time zone, across clock changes.
- **Input:** the history needs `number`, `at`, `side`, `field` and `new_value`. `side` says who made the change: `caller`, `us` or `provider`. A bad row is named by file and line.
- **Which month:** a ticket counts in the month of its last resolution, for the provider that resolved it. Raising a priority starts a new clock.
- **Tests:** the clock, credit and deadline rules are checked against cases worked out by hand, including the clock change, a holiday, a reopened ticket and a lowered priority.
- **Limits:** only time to resolve is checked, not time to first response. Any comment to the caller counts as a question, so read the quoted comment before you claim. Tickets still open are not reviewed.
- **Not included:** a live link to a ticket system, sign-in, and sending the notice.
