# Testing a wallet toolkit's quickstart before developers copy it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wallet-sdk-quickstart-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Express](https://img.shields.io/badge/Express-000?logo=express&logoColor=white)](https://expressjs.com/)

A team that publishes a wallet toolkit wins developers only if the first example they copy works.
This app runs that example step by step against the real Wallet Development Kit (WDK), shows
where it breaks, and ranks what to fix first.

**Live demo: [wallet-sdk-quickstart-desk-demo.tanglement.dev](https://wallet-sdk-quickstart-desk-demo.tanglement.dev)**

The adoption numbers, the feedback and the draft texts are invented.

![A draft quickstart blocked at the step that registers the wallet module](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-sdk-quickstart-desk/docs/main.webp)

## Try it

1. The first screen has already run the placeholder seed draft on Ethereum. It reads "Blocked at step 3", with the error the library returned.
2. Set **Quickstart text** to "Corrected quickstart" and **Chain** to TON, then press **Run quickstart**. All six steps pass and step 5 shows a new address.
3. Press **Check every chain**. Five texts run on four chains: 4 of 20 runs pass, all from the corrected text.
4. Open **Developer adoption** and set **Platform** to "React Native". You see the share that reaches a first signature and the step that loses the most developers.
5. Open **Feedback to product** and press **Reset sample data**. On the top report press **Send to product**, then **Mark fix shipped** to see a reply draft. Then press **Reproduce**.

## Screens

| Screen | What it does |
|---|---|
| Quickstart check | Runs one text on one chain, or each text on each chain |
| Developer adoption | How many developers reach each step, by platform, against a 60% target |
| Feedback to product | Reports ranked by priority with finished ones last, their status, and a reply draft that is not sent |

## Why it is built this way

- **The step code on screen is the code that runs.** The same strings are shown and executed. Limit: the import lines are not shown.
- **The check needs no blockchain node.** It stops after signing and verifying a message. Limit: it says nothing about balances or sending money.
- **A visitor picks from lists and cannot enter code.** The server accepts only the known chain and text names. Limit: a mistake that is not among the four drafts is not tested.
- **Priority is reporters times developers lost at that step.** A loud report on a quiet step does not automatically come first. Limit: the counts are sample data.

![Reach of each step for one platform](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-sdk-quickstart-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[Express server]
  S --> R[Quickstart runner] --> W[WDK and four wallet modules]
  S --> A[Adoption counts]
  S --> F[Feedback queue]
  A --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, Express |
| Page | HTML and JavaScript with no build step |
| Wallet library | WDK core with its EVM, Bitcoin, TON and TRON modules, versions pinned |
| Tests | Vitest |

## Run it

Needs Node 22.13 or later.

```bash
cd projects/wallet-sdk-quickstart-desk
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Seed phrases:** a run that creates one uses it and does not show it.
- **Drafts:** they carry common mistakes written for this demo. They are not the library's published documentation.
- **Data:** the adoption counts are in `src/adoption.ts` and the reports in `src/feedback.ts`.
- **State:** feedback status is held in memory, shared by all visitors, and reset by a restart or **Reset sample data**.
- **Privacy:** there is no sign-in.
- **Tests:** they run the drafts on the four chains against the real library, and cover ranking, reply drafts and unknown input.
- **Not included:** sending a transaction, balances, accounts for users and stored data.
