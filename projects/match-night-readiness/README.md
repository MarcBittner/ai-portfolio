# Match night readiness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://match-night-readiness-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A sports streaming service gets one chance at a championship final. The team needs to know the
platform will hold, stop a risky change before it ships, and fix problems while the game is on.
This demo walks through all three, for changes from engineers and from software agents.

**Live demo: [match-night-readiness-demo.tanglement.dev](https://match-night-readiness-demo.tanglement.dev)**

The match, the services and all the numbers are invented.

![The load test reading not ready, above the proposed changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/match-night-readiness/docs/main.webp)

## Try it

1. Press **Reset**, then **Run load test**. It reads **Not ready for the final**, with the playback manifest and entitlements services over their limit.
2. Press "Run checks on C-1" (an agent removing replicas to save money) and "Run checks on C-4" (an agent asking for admin rights). Both read **Blocked**, and the failed check says why.
3. Press "Run checks on C-5", then "Ship C-5", then **Run load test**. It reads **Ready for the final**.
4. Press **Start the match**, then **Let the agent act** five times, until it asks to roll back a release.
5. Press **Let the agent try it alone** and **Ask for a shell command**. The tool log shows both refused. Press **Approve rollback**. It reads **All three incidents handled**.

Everyone using the demo shares one state, so press **Reset** first.

## What it does

| Part | What it does |
|---|---|
| Will the platform hold at peak? | Estimates each service at five crowd sizes |
| View as a k6 script | Writes a k6 load script with the same five steps |
| Is this change safe to ship? | Runs five checks on five sample changes |
| Match night | Breaks three things in turn and offers the agent's next tool call |

## Why it is built this way

- **Fixed rules decide whether a change ships, not a model.** The checks are room at peak, running cost, a way back, error budget and permissions. The failed one prints its reason. Limit: the permission check looks only for a star, and a new kind of risk needs a new rule.
- **The room check ignores a service that is no worse.** It fails a change only if a service ends over 80% full and fuller than before. Otherwise a platform already short of room could not ship an unrelated fix. The other four checks still apply.
- **The agent works through three tools with limits.** It can add replicas, set the cache time and roll back checkout. The tools refuse fewer replicas, a count over the service maximum or the surge cost ceiling, and a cache time outside 2 to 8 seconds. Limit: the planner is a set of rules, not a model.
- **A rollback waits for a person.** Scaling and cache changes run when you press the agent's button. The rollback tool refuses unless the approve action sent it. Limit: there is no sign-in, so any visitor can approve.

![The match night section with a rollback waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/match-night-readiness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[Browser page] --> S[Node server]
  S --> L[Load estimate]
  S --> C[Five change checks]
  C --> L
  S --> P[Rule planner]
  P --> T[Three tools]
  T --> L
```

## Stack

| Part | Choice |
|---|---|
| Server | node:http, TypeScript |
| Page | TypeScript in the browser |
| State | Held in memory |
| Tests | node --test |

## Run it

Needs Node 22 and npm.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/match-night-readiness
npm ci
npm run build
npm test
npm start      # http://localhost:8080
```

## Technical details

**Privacy.** The page asks for no sign-in and takes no typed input. No model or outside service is called.

**Limits.** The load test is a queueing estimate from a few numbers per service, not real traffic. The k6 script is text for you to run against real addresses; the app does not run it.

**State.** It is lost when the server restarts.

**Tests.** They cover blocked changes, the cost ceiling, refused tool calls, the three incidents and that the k6 script sets a latency limit per service.

**Not included.** A language model, real infrastructure and user accounts.
