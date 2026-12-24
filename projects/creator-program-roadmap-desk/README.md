# Creator Program Roadmap Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://creator-program-roadmap-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Brands and agencies that run creator programs ask their software vendor for many things, and the
loudest request is not always the one that costs them time. This app is for the product manager
who has to choose. It scores each request by the hours customers lose and the revenue at
risk, against the effort to build it, and drafts the reply to those who asked.

**Live demo: [creator-program-roadmap-desk-demo.tanglement.dev](https://creator-program-roadmap-desk-demo.tanglement.dev)**

The accounts, quotes, hours and revenue are invented.

![Ranked asks with verdicts beside the plan for this cycle](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-program-roadmap-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then open **More filters in creator search**. 9 accounts asked for it and 2 of them work around it today, so the verdict is "Loud, not lived".
2. Press **Ship it**. The app refuses until you write why. Fill in **Reason (needed to say no)** and press **Not now**. The reason appears under **Not doing, and why**, and a draft note to the accounts is ready.
3. Open **See which free samples turned into posted videos** and press **Ship it**. **This cycle** shows 6 of 12 engineer-weeks used.
4. Under **Log a call**, keep the account shown, pick the same ask, write a line in **What they said** and press **Save call**. The number of accounts that said it goes from 3 to 4, and the quote is in the list.

## What it does

| Part | What it does |
|---|---|
| Ranked asks | Orders requests by score, with a verdict and the evidence. **Show** narrows it to brands or agencies |
| This cycle | Counts the engineer-weeks used and lists what ships and what does not |
| Log a call | Adds a quote and counts the account as asking |
| From calls | Quotes behind the open request, from brands and agencies alike |
| Draft note to the accounts that asked | Text to copy. The app does not send it |

## Why it is built this way

- **Loud requests go to the bottom.** If at least 3 accounts ask and under 40% of them work around the gap, the request sorts below the others, whatever its score. With fewer askers the rule does not apply: show agencies only, and the filter request becomes "Table stakes".
- **Going against the evidence takes a written reason.** Shipping a loud request, or saying no to a request, needs 15 characters. Spaces at the start and end are left out of the count, spaces in the middle are not. The app checks length, not meaning, so 15 random letters pass.
- **The cycle has a hard limit.** Shipping past 12 engineer-weeks is refused, with the weeks still left. The estimates are typed into the sample data, so the plan is only as good as they are.
- **An account counts once per request.** Ten calls from one customer add ten quotes and one asker. Two accounts that belong to the same company would count as two.

![A refused decision with the reason field and the quotes behind the request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-program-roadmap-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React] --> S[Node server]
  S --> D[(SQLite in memory)]
  D -->|one evidence query| J[Verdict and score]
  J --> R[Ranking, plan and draft note]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, bundled with esbuild |
| Server | Node 22 with its built-in HTTP server |
| Data | SQLite through `node:sqlite`, in memory |
| Tests | The Node test runner, for the rules and the API |

## Run it

Needs Node 22.13 or newer.

```bash
cd projects/creator-program-roadmap-desk
npm install
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Score:** hours lost per week, plus thousands of dollars at risk, divided by engineer-weeks. It is a plain sum, not a forecast.
- **Revenue at risk:** counts accounts that asked and are renewing, have left, or were a lost deal. An active account adds a voice, not a dollar.
- **Privacy:** visitors share one board, so what you type can be seen by others until someone resets it. Do not enter real customer quotes.
- **Data:** 22 accounts and 7 requests, built at each start and lost on restart. The call log stops at 500 calls.
- **Limits:** decisions use the verdict over the whole customer list, also when a filter is on. The hours by hand are sample data and cannot be edited in the app.
- **Not included:** a model, sign-in, sending the note, or a link to a CRM or call recorder.
