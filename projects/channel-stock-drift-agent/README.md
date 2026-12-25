# Stock Count Drift Finder

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

An online seller shows one stock count in a webstore, two marketplaces and an accounting
ledger. Over a day those numbers drift apart. This app replays an invented day, finds
where they disagree, says why, and proposes repairs that wait for your approval.

There is no live demo. Run it on your own computer with the commands under Run it.
All products, orders and channels are invented.

![Stock counts per channel with one wrong cell and the finding below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/channel-stock-drift-agent/docs/main.webp)

## Try it

1. The flash sale day is already picked. Press **Run the day**. One count is red: Marketplace B shows 10 posters when 5 are left.
2. Press **Explain** to read the cause, then **Approve repair**. The cell turns green and the **Audit log** records the change.
3. Press **Reset demo**, pick **A webhook is lost, another arrives twice**, and press **Run the day**. Two findings appear: one order never reached the master ledger, and one was counted twice.
4. Press **Reset demo**, pick **Two channels sell the last units** and run it. The finding says it needs a person and offers no repair.
5. Open **Eval**. The table shows each injected fault and how many cases passed.

## Screens

| Screen | What it does |
|---|---|
| Stock | Pick a day, see counts per channel, read findings, approve or reject repairs, and read the audit log |
| Eval | Scores the finding rules on seeded days, most with one injected fault |

## How the AI is kept honest

- **Code finds the drift and builds the repair.** It compares the master ledger, channel counts, retry log, order list and channel notes. Limit: it knows only the fault kinds written into it.
- **A model sentence is checked for numbers.** Each run of the digits 0 to 9 in it must appear in the finding's facts or evidence, or a template is shown. An empty or very long reply is replaced too. Limit: a number written as a word passes, and so can a wrong sentence.
- **An unfamiliar note can go to the model.** With a gateway set and the box ticked, a note the word rules do not know is sent to it, and a cause word found in the reply is used. A hand edit then offers a repair. Limit: the model can be wrong, so read the note before you approve.
- **Some findings are left to a person.** Overselling, pack-size mismatches and unexplained differences carry evidence and no repair. Limit: a person has to act outside this app.

![A webhook day with two findings and their proposed repairs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/channel-stock-drift-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[Web page] --> S[Node HTTP server]
  S --> P[Pipeline]
  P --> Sim[Simulated day]
  P --> R[Reconciler]
  P -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node `http` |
| Page | HTML and plain JavaScript |
| Tests | Node test runner |

## Run it

Use Node 20. On Node 22 the `npm test` command fails to find its test folder. Then open port 8080.

```bash
npm ci
npm test
npm run eval
npm start
```

## Technical details

- **Simulation:** a webhook is counted once per event id. A push sets the channel's count outright. A blocked channel answers with status 429, and the push tries again 1, 3 and 7 simulated seconds after the first call.
- **True count:** starting stock minus the orders in the day's order list.
- **Repairs:** approving applies the steps and reconciles again. A finding left to a person has nothing to approve.
- **Eval:** 9 classes of day, one of them with no fault, with 12 seeds each. `npm run eval` fails if a case is wrong or fewer than 108 pass. It runs without a model.
- **Model:** set `LLM_GATEWAY_URL` to use it. The checkbox on the page turns it off. Without a gateway, explanations come from templates, and an unfamiliar note stays unexplained.
- **State:** held in memory per browser and dropped after 30 minutes without use, or sooner when many browsers are connected.
- **Not included:** real marketplace connections, sign-in, returns and partial order edits.
