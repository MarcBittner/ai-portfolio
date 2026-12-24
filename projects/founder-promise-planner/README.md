# Founder Promise Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://founder-promise-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

In a new company the founder promises things on calls, and one engineer has to build them. This app
checks a new promise against all the others, says which shortcuts are safe, and works out what to
tell the customer when the answer is not a plain yes.

**Live demo: [founder-promise-planner-demo.tanglement.dev](https://founder-promise-planner-demo.tanglement.dev)**

All customers, dates and amounts are invented.

![The plan with a founder's note, the promises made and the weeks ahead](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/founder-promise-planner/docs/screenshot.png)

## Try it

1. Press **Read the note**. The founder's call note becomes a customer, a date, an amount and a list of needs, each with the words it came from.
2. Press **Can we keep it?** The answer is **Not as promised**. The customer dates could be met, but only with shortcuts that cannot be repaid by 2 April: 52.3 build days are needed and 49 are available.
3. Under **What we can say instead**, each answer says why it fits. Press **Choose this answer** on the first one. The nightly export moves to 2 February, and all 4 promises hold.
4. Under **This week**, press **Takes a day longer** on the first piece. The plan breaks again and new answers appear. Press **Undo**.
5. Press **Copy decision note** for a page the founder can read: what to tell customers, what to build this week, which shortcuts to take and which to refuse.

## Screens

| Screen | What it does |
|---|---|
| Plan | Note, promises, verdict, answers, week by week work and the decision note |
| Ways to build | Each piece with its proper way, shortcut or hand work, what each costs, and why one is chosen. **Use this way** overrules the planner |
| Your data | The whole plan as JSON: edit, open a file, download, or press **Use this plan** |

## Why it is built this way

- **A shortcut is a loan.** It saves days now, can cost weekly hand work for each live customer, and must be replaced inside the planning window, unless its days to replace are set to 0. A plan that meets the customer dates but cannot repay its shortcuts does not hold.
- **One-way doors need a person.** Throwing away original files cannot be repaired later. The planner does not pick a way marked like this by itself. It shows when one would make the plan fit, and the reader must press **Accept the risk** or **Use this way**.
- **The answer is worked out, not guessed.** The planner searches the mixes of ways and drops only those that cannot win. A test compares it with a second, slower program that tries each mix and each order of work on 600 small random plans.
- **A no comes with a date, if one exists.** Each answer is a full plan that holds. It is found by trying each later working day up to the end of the window, because hand work can make a later day worse.
- **The note reader has to prove what it says.** A language model can read the note. Code refuses a customer, date, amount or need when its quoted words are not in the note. It can still misread, so the reader checks the form. Without a model, plain rules read it. The screen says which of the two did.

![Answers to a promise that does not fit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/founder-promise-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  subgraph B[Browser]
    U[React screens] --> E[Planner in TypeScript]
    U <--> L[(Local storage)]
  end
  U -->|note| A[FastAPI]
  A -->|optional| M[Language model]
  M --> C[Checks against the note]
  A --> R[Plain rules]
  C --> U
  R --> U
```

## Stack

| Layer | Choice |
|---|---|
| Planner and screens | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, httpx |
| Model | Optional: a server that answers `/v1/chat/completions` without a key |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t founder-promise-planner .
docker run -p 8080:8080 founder-promise-planner
# with a model: add -e LLM_GATEWAY_URL=https://your-gateway
```

## Technical details

- **Privacy:** the plan stays in the visitor's browser. The note is sent to the server to be read, and to the model when one is connected. The app does not store or log it.
- **How it plans:** one engineer does one thing at a time, in order of the dates. At each date, the work due must fit in the build days left after support and hand work.
- **Cautious on purpose:** hand work is counted until the day its replacement is due, even when the replacement is finished earlier.
- **Limits:** 14 pieces, 8 promises and 26 weeks. Working days are Monday to Friday, and public holidays are not taken out. At most 120 model calls an hour for each server process.
- **Estimates:** the days are typed in by people. The planner does not know if they are right. 
- **Data:** the sample starts on 4 January 2027. **Reset sample data** brings it back.
- **Tests:** planning rules worked out by hand, the guided path with its numbers, a plan followed to its end, and a model that is wrong, slow or gone.
- **Not included:** sign-in, a shared plan for several people, a calendar or ticket connection.
