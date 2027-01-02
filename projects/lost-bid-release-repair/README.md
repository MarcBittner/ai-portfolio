# A release lost auction bids: stop it, repair each sale

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A new version of an auction's software answers fast and without errors, yet tells some bidders who were in time that the auction is over. This app is for the engineering manager who answers for that release. It stops it and says what each sale needs.

The marketplace, houses, bidders, staff and all figures are made up.

![The result after one afternoon: when it was stopped and which sales open again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lost-bid-release-repair/docs/screenshot.png)

## Try it

1. Keep **1 in 10 bidders** and press **Run the afternoon**. It reads: stopped at 1:25 PM, 16 bids on 5 houses wrongly turned away, 3 sales open again, 1 stands, 1 needs a person.
2. Press **Show its last minutes** on the first house. You see each bid, where the end should have moved and the wrong answers.
3. Choose **1 in 10 houses** and press **Run the afternoon**. Same bids, same fault: now 12 bids on 4 houses.
4. Press **Send this plan to the sales desk**, then **Download the record**. Nothing is really sent.

## What it does

| Part | What it does |
|---|---|
| The afternoon | 160 houses with auctions ending between 1 PM and 4 PM and about 2,000 bids |
| The result | When it stopped, which winner messages are held, and each sale: open again, stands, or a person decides |
| How often is this right? | Counts on made-up releases and sales, next to common simpler methods |
| The record | One page: times, each decision, the cause, two follow-ups with owners |
| Reset sample data | Back to the first visit |

A bid in the last 3 minutes gives everybody 3 more minutes. Version 2 takes bids into a queue and judges them by the time a worker picks them up.

## Why it is built this way

- **Every answer is judged again from the log.** Error share and speed can stay normal while answers are wrong. The watcher uses its own few lines, sharing no code with either version. One surely wrong answer takes the new version's share to zero 20 seconds later.
- **It admits what it cannot settle.** The front door clocks differ by up to 50 thousandths of a second. A bid within 100 thousandths of the end stops nothing and goes to a named role.
- **A lost bid never wins by itself.** Others were not given their 3 minutes. Seven ordered rules decide, and the best case is opening again once the bidder confirms.
- **The counts are shown side by side.** On 30 faulty and 30 good releases the watcher let 1 through and stopped no good one. A guard comparing both versions every 5 minutes let 20 through, stopped 1 good one, and stopped 7 faulty ones by chance before any wrong answer.
- **The cost shows too.** On 120 made-up sales the rules sent 60 to a person. Reopening every house with a late refusal left 3 closed and opened 5 for nothing. The rules made neither error, which is expected: one author wrote rules and cases.

![A house's last minutes with the end moving and the wrong answers marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lost-bid-release-repair/docs/detail.png)

Over 200 made-up afternoons, the middle number of harmed houses is 2 when split by bidders (range 1 to 11) and 3 when split by houses (1 to 8). The middle stop is 1:25 PM for both. The runs do not clearly favor either choice.

## Who runs it this way

Public pages, opened on January 1, 2027:

| Page | What it says | Used here for |
|---|---|---|
| [US government real estate auctions, terms](https://realestatesales.gov/terms/) | After a suspension for technical problems or other bidding issues, the government determines the high bid, re-opens bidding and lets the auction go on by its bidding terms | Opening a sale again instead of naming a winner |
| [The same site, questions](https://realestatesales.gov/faq/) | An auction ends only after a period without bids. After a technical interruption, its length and the number of bidders affected may prompt an extension | The moving end |
| [Google SRE workbook, canarying releases](https://sre.google/workbook/canarying-releases/) | The small group should represent the whole, its numbers should be read apart, and damage grows with the traffic it gets | A small first share |
| [LaunchDarkly, rollout by attribute](https://launchdarkly.com/docs/home/releases/attribute-rollout.md) | All with the same value of a chosen attribute get the same version | The split by houses |
| [Cloudflare, percentage rollouts](https://developers.cloudflare.com/flagship/targeting/percentage-rollouts/) | A chosen attribute decides the bucket, and the same value stays in it | Either split |
| [Argo Rollouts, analysis](https://github.com/argoproj/argo-rollouts/blob/master/docs/features/analysis.md) | An example guard measures the success share every 5 minutes; after three bad measurements the share goes back to zero | The usual guard in the counts |
| [Google SRE book, postmortems](https://sre.google/sre-book/postmortem-culture/) | A written record with causes and follow-up actions, without blame | The record |

None of these describes judging each refused bid again from the log: that is this demo's own addition. The seven repair rules are its own too. They are not legal advice; a real marketplace follows its terms of sale and the law.

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL| A[Node server]
  A --> R[run.ts: afternoon and queue]
  R --> V[version 1 and version 2]
  R --> W[watcher.ts]
  A --> D[decide.ts: repairs]
  A --> S[(SQLite: runs and bid log)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| Server | Node 22, the `graphql` package, one endpoint |
| Data | SQLite through `node:sqlite`, emptied at start |
| AI | None: fixed rules |
| Tests | Vitest, TypeScript in strict mode |
| Container | Docker, `node:22-alpine` |

Kotlin, AWS and Kubernetes do not run here. As a plan only: there the split would be a traffic weight or flag rule, and the stop would set that weight to zero.

## Run it

Needs Node 22.

```bash
cd projects/lost-bid-release-repair
npm ci
npm run typecheck
npm run build
npm test
npm start
```

Then open http://localhost:8080. `npm run stats` computes the counts again.

## Technical details

- **Privacy:** no sign-in, no upload, no outside calls.
- **Limits:** bids are fixed in advance, so a bidder told the auction is over may still press again. That raises the count of wrong refusals.
- **The afternoon shown:** one fixed seed, picked because it has all three kinds of decision.
- **Data:** made by a seeded generator. The truth used for counting is a separate file the watcher never reads.
- **Tests:** both directions of the fault, clock margin, order of lost bids, sending twice, and one test marked as expected to fail on version 2.
- **Assumptions:** 3 minute extension, winner told 5 minutes after the end, price steps and reserves are made up.
- **Left out:** a dashboard for many services, since one result shows the job. Putting bids back automatically, since others were owed time to answer.
- **Main choice:** judge each answer from the log. Not taken: compare error and refusal rates only, which the counts show missing most faults here.
- **At ten times the size:** the watcher would follow the log as a stream per house, not replay it in memory.
- **People's data:** none is real. Runs stay in a file inside the container. A real bid log is personal data; the law that applies was not researched.
