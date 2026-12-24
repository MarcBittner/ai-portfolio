# Provider SLA Dispute Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://provider-sla-dispute-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An outside IT provider sends a monthly report that says 96 % of tickets were solved in time, while
staff remember waiting for days. This app counts the month again from the ticket history and the
contract. It tells the person who signs the report whether to dispute it, by which day, for how
much, and how well the claim holds.

**Live demo: [provider-sla-dispute-desk-demo.tanglement.dev](https://provider-sla-dispute-desk-demo.tanglement.dev)**

All providers, tickets and contracts are invented.

![Three provider reports with the decision for each, and the reason for the first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-sla-dispute-desk/docs/screenshot.png)

## Try it

1. Read the first row. **Norvane Networks** reports 96.4 % on P2. The ticket history says 77.4 %. That is a credit of $5,760 that its own figures do not show, with three business days left to dispute.
2. In the ticket list, press **INC0041374**. Two bars show the same ticket: 3 h 30 min their way, 12 h 20 min by the contract. The caller answered at 11:40 and the ticket stayed on hold until 20:30.
3. Press **Give up ticket** on that row. The credit above the list drops to $3,840, because P2 is now above 80 %. **If they push back** shows what is left after each further loss.
4. Press **Write the dispute notice**. The text asks for $3,840 and leaves out the ticket you gave up.
5. Press **Quillmere Rooms**. Its window has closed, so $740 is lost. Set **Review date** to 10 December 2026 and the advice turns into a dispute.

## What it does

| Part | What it does |
|---|---|
| Provider table | Reported and recounted result, credit by each, last day, decision |
| Decision | Dispute, correct in their favour, too late to claim, or accept, with the reason |
| Tickets | Tickets whose result differs between report and history, with both clocks and the history rows |
| If they push back | The credit left after each lost ticket, and after each lost point of the contract |
| Long waits that broke nobody's target | Tickets passed between teams while each kept its own time |
| Use your own files | Paste, edit or open the three files |

## Why it is built this way

- **Every minute has a reason.** The app starts from the provider's way of counting and switches on one contract rule at a time, so the minutes add up. That starting point is an assumption: when the reported time is more than five minutes away from it, the page says so.
- **Pauses must be earned.** A hold for the caller pauses the clock from the question until the answer. A hold with no question, or for a reason the contract does not list, does not. The app sees only the ticket, not a phone call.
- **It also finds errors against the provider.** Pellworth Endpoint's figures give a credit of $2,480 it does not owe: they count 12 hours the customer's own team held a ticket. No button hides that correction, but you can edit the text before you send it.
- **The weak spot is shown before the meeting.** For up to 12 lost tickets the app searches the combinations and shows the worst credit. In a very large month it stops sooner.
- **Missing evidence is not a claim.** A ticket with a broken or cut off history keeps the provider's figure and is listed as not judged. You check it by hand.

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

Then open http://localhost:8080. For the tests, with Node 22 and Python 3.11:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** files are read in the browser tab and not sent. The page's security policy stops its scripts from calling other addresses. **Reset sample data** clears them.
- **Time:** history times are read as UTC unless they carry an offset. Deadlines and service hours use the contract's time zone.
- **Input:** the history needs `number`, `at`, `side`, `field` and `new_value`. A bad row is named by file and line.
- **Which month:** a ticket counts in the month of its last resolution. Raising a priority starts a new clock.
- **Tests:** the rules are checked against cases worked out by hand.
- **Limits:** only time to resolve is checked, not time to first response. A comment to the caller counts as a question, so read it before you claim.
- **Not included:** a live link to a ticket system, sign-in, and sending the notice.
