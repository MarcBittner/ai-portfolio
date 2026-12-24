# Leaver Queue Race Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leaver-queue-race-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.25](https://img.shields.io/badge/Go-1.25-00ADD8?logo=go&logoColor=white)](https://go.dev/)

When somebody leaves a company, their access must go off within minutes. On a shared identity
platform, one large customer can fill the queue and make everybody's leavers wait. This app replays
such a morning, tests a fix, and shows the new fault that the obvious fix brings.

**Live demo: [leaver-queue-race-desk-demo.tanglement.dev](https://leaver-queue-race-desk-demo.tanglement.dev)**

All tenants, accounts and times are invented.

![36 of 44 leavers kept access past the target while one tenant filled the queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-queue-race-desk/docs/screenshot.png)

## Try it

1. Read the first screen. One tenant asked for 1,200,000 accounts to be read again, and 36 of 44 leavers kept access past the target.
2. Press **Let leavers go first**. No leaver is late now. But 26 changes did not last, 10 more than today. Pages with older data were written after them, so the platform's record shows 18 leavers as active again.
3. Press **Guard the writes**. The guard refuses the 26 old values, and the table shows 0 changes written over.
4. Press **Plan the rollout**. Shipping the queue change first stops at its second stage. Shipping the guard first gets through.
5. Under Settings, press **Find the smallest change**. It replays 96 combinations of settings. It also says how many workers the old queue would need before no leaver is late: 224 in place of 24, tried in steps of 8.

## What it does

| Part | What it does |
|---|---|
| Today's queue and your change | Late leavers, changes written over and longest aggregation, side by side |
| Every request, from asked to done | One line per leaver or joiner, one bar per aggregation, by tenant |
| Changes that did not last | When the data was read, when the change was made, which page wrote over it |
| Which part ships first | Both rollout orders, stage by stage, with a verdict |
| Settings | Queue rules, write guard, workers and targets |
| Event log | Edit the morning, paste your own log or open a file |

## Why it is built this way

- **The slow queue was hiding a race.** An aggregation reads its accounts when it is asked for and writes them page by page. A change made in between is overwritten. A faster lane for leavers puts more changes into that gap. The model assumes one read at the start, which is the worst case.
- **The guard compares two times.** A page may not overwrite an account that changed after the page's data was read. It stops that one fault. It does not make anything faster.
- **A stage can pass and prove nothing.** The first stage goes to the quietest tenant, where no change races older data. The desk counts the races in each stage and says so when there are none. Its stop rule looks at late leavers and overwritten changes, not at aggregation time.
- **The advice follows the targets.** It takes the fewest changes that meet them. Ask for one minute and it adds reserved workers, because a running page takes 90 seconds and is not interrupted. It tries a fixed set of limits, not every number.

![Both rollout orders: the queue change first stops at its second stage, the write guard first gets through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-queue-race-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps log and settings] --> H[Go HTTP server]
  H --> P[Log reader]
  P --> R[Replay: queues, workers, writes in virtual time]
  R --> J[Judge: targets, advice, rollout stages]
  J --> H
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.25, standard library only |
| Engine | Go package `engine`, an event replay with a heap of finish times |
| Front end | HTML, CSS and JavaScript without a build step, embedded in the binary |
| Tests | Go testing with the race detector |

## Run it

Needs Go 1.25.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/leaver-queue-race-desk
go test -race ./...
go run .
```

Then open port 8080. Set `PORT` for another one.

## Technical details

- **Privacy:** the log and settings stay in your browser and are sent with each replay. The server computes the answer and keeps no copy. A restart of the server loses nothing.
- **Order:** changes to one account run one at a time in the order asked, also when a failed attempt is retried after 30 seconds, then 60, and so on.
- **Fixed figures:** a page is 500 accounts and 90 seconds, a leaver or joiner 4 seconds. They are assumptions of this demo, not measurements.
- **Time limit:** a search or rollout plan is stopped after 20 seconds with a message. Very large logs can reach it.
- **Limits:** 2,000 log lines, 40 tenants, 200 workers, 6,000,000 accounts in one log.
- **Tests:** small logs worked out by hand, and 400 random logs that check order, completion and the guard.
- **Not included:** a live queue, database or connector, sign-in, and the rate limits of target systems. It is a replay for a decision, not the worker itself.
