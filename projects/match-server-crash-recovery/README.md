# The server under a match dies: do the players get it back?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://match-server-crash-recovery.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

A match server is the program that runs one game for four players. When it crashes late at night, their progress can go with it. This page crashes one for real and shows who gets back, how fast, and what they lost.

**Live demo: [match-server-crash-recovery.demo.tanglement.ai](https://match-server-crash-recovery.demo.tanglement.ai)**

All players, levels and items are made up. The players are scripted bots.

![A running match on one of three match servers, with the button that kills it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/match-server-crash-recovery/docs/screenshot.png)

## Try it

1. A match starts when the page opens. Press **Kill this server**. After about 1.6 seconds all four bots are back on another server. A timeline and a table show what happened.
2. Under **Save the match every**, choose **30 s**. Wait ten seconds and press **Kill this server** again. About ten seconds of play are lost. The table below shows 60 writes per match instead of 360.
3. Press **Freeze this server instead**. The server is only paused. It wakes after its match has moved and tries to save. You see the save refused, with the old number and the new one.
4. Press **Reset sample data** for a fresh match.

## What it does

| Part | What it does |
|---|---|
| Three servers | Real processes. One runs your match, two wait, a dead one is replaced |
| Kill | Ends the process with SIGKILL |
| Freeze | Stops it with SIGSTOP between preparing a save and sending it, then resumes it |
| Timeline | Last heartbeat, server given up, match loaded, each bot back in, all measured |
| Player table | Level section, ammunition and items before and after, and what is gone |
| Cost table | Writes in a 30-minute match (a made-up length) and their price for a million matches |

The price is one write of up to 1 KB at $0.625 per million, from [DynamoDB on-demand pricing](https://aws.amazon.com/dynamodb/pricing/on-demand/), US East (N. Virginia), [price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonDynamoDB/current/us-east-1/index.json) published 10 December 2026. A refused write is [charged too](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/read-write-operations.html).

## Why it is built this way

- **A silent server is given up.** Each server writes a heartbeat (an "I am alive" note) to the store. After three periods of 0.5 seconds without one, its match moves.
- **An old owner cannot overwrite the match.** Every move raises a number. A Redis script compares the number on each save with the stored one, in one step. A test switches the check off and watches the old copy win.
- **Only one server owns a match.** Owner and number change together, and only if nobody else moved it first. A test sends twenty takeovers at once and one succeeds.
- **The loss has a ceiling.** Saves are counted in game steps, so what is lost is never more than one save interval. The game clock waits until all four are back.
- **Joining twice gives one seat.** One bot joins twice on every return, and still has one seat.

![A frozen server's save refused, with both numbers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/match-server-crash-recovery/docs/detail.png)

## Who runs it this way

- [Agones](https://agones.dev/site/docs/guides/health-checking/), an open system for game servers on Kubernetes, marks a server unhealthy when its health call stops arriving. In its [example settings](https://github.com/googleforgames/agones/blob/main/examples/gameserver.yaml) the default period is 5 seconds and the failure threshold is 3. This demo keeps the 3 and shortens the period.
- The number on every save is the [fencing token](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html) from a well-known article on distributed locking.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Go web app]
  W -->|kill, stop, continue| S[3 match server processes]
  S -->|heartbeat, fenced save| R[(Redis)]
  W -->|read heartbeats, move match| R
  P[4 bots] <-->|unix socket| S
```

## Stack

| Layer | Choice |
|---|---|
| Program | Go, one binary for the web app, the bots and the match servers |
| Store | Redis, inside the container, through go-redis, with Lua scripts for save and move |
| Page | Plain HTML, CSS and JavaScript |
| Tests | Go tests with a real Redis and real processes |
| Container | Alpine |

## Run it

Needs Docker.

```bash
cd projects/match-server-crash-recovery
docker build -t match-recovery .
docker run --rm -p 8080:8080 -m 256m match-recovery
```

Open http://localhost:8080. For the tests, install Go 1.26 and `redis-server`, then run `go test -race ./...`.

## Technical details

- **Privacy:** no sign-in and no personal data. One cookie holds a random match key.
- **Limits:** 20 matches at once. A match ends after three minutes, or 30 seconds after its page stops asking. The 21st visitor is asked to wait.
- **Data:** kept in Redis memory only.
- **Clock:** heartbeats are timed by the machine's steady clock. A wall clock that jumps would make a live server look silent.
- **Tests:** the refused save, the single owner, kill, freeze, a crash nobody asked for, all servers silent at once, the 20-match cap and reset.
- **Assumptions:** a save fits in 1 KB. Heartbeats are not priced.
- **Left out:** skill matching, a drawn game, chat, accounts, a world map and forecasts.
- **Main choice:** Redis, not SQLite. A paused process holding a file lock could stall every writer.
- **At ten times the size:** one server process would need to run many matches, and one watcher could no longer poll every heartbeat. The store would need a replica that never lets a number go backwards.
- **Weak point:** the store is one node. If it dies, matches and numbers are gone.
- **Legal duties:** a live game would hold player identities and owe privacy duties for them. This demo holds none.
