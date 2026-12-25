# Turn leaked personal data alerts into cases

[![Live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://exposure-alert-pipeline-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node](https://img.shields.io/badge/Node-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

When an executive's home address or password turns up where it should not be, someone has to find out
and act. This service takes those alerts in, scores them, groups a repeat of the same kind and value for one person into a single case and picks a queue.

**Live demo: [exposure-alert-pipeline-demo.tanglement.ai](https://exposure-alert-pipeline-demo.tanglement.ai)**

That demo is off today and forwards to this folder. All data is invented.

![The page after the guided scenario](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-alert-pipeline/docs/main.webp)

## Try it

Start it (see Run it) and open http://localhost:8080.

1. On a freshly started server, press **Run guided scenario**. A log shows a critical malware alert accepted, the same request answered as a replay, and a reused key with a different body refused.
2. Wait about fifteen seconds. A breached password seen twice becomes one case with 2 sightings. An address alert fails four times and shows as dead.
3. Press **Replay** beside the dead event. It completes, and a third case appears.
4. In **Signed in as**, choose **demo-alice**. You see only that member's cases, and the event queue is refused.

## What it does

| Part | What it does |
|---|---|
| Guided scenario | Sends the sample alerts and logs each answer |
| Pipeline health | Counts events by state, cases and notices sent, with two buttons that make the notifier fail |
| Cases | Severity, score, queue and number of sightings |
| Events and dead-letter queue | Recent events with status, tries and last error |
| Audit trail | Recent cases opened or merged, and replays |

The same work is open over a REST API with a bearer token. A worker
checks the queue about twice a second.

## Why it is built this way

- **A resent alert is recognised by its key.** A repeat of the same request with its `Idempotency-Key` returns the first event. Keys are shared across accounts.
- **A failed notice rolls the case back.** The case write and the send share one database transaction. The notifier here is simulated, so a real one that sends and then errors would send twice.
- **A failing event is tried four times, then parked.** The waits are at least 1, 2 and 4 seconds. An analyst can put a parked event back in the queue.
- **Some personal details are masked before storage.** A value holding `@` is treated as an email. Otherwise a home address alert loses the text before its first comma, or is hidden whole without one. Some number shaped values are treated as phone numbers. Other text, and the source field, can be stored as sent.

![The dead-letter queue with an event to replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-alert-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Page or API caller] --> H[Node HTTP server]
  H -->|queued event| D[(SQLite)]
  W[Worker timer] --> D
  W --> S[Score and pick a queue]
  W --> N[Simulated notifier]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node, the built-in HTTP server |
| Data | `node:sqlite` with two versioned migrations |
| Page | A page and its script served by the app |
| Tests | The Node test runner |

## Run it

Tested with Node 22.24; `package.json` asks for 22.18 or newer. No keys and no database server. From this folder:

```bash
npm install
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Scoring:** each kind of alert has a base score. A financial account adds 20, a family member 10 and a repeat sighting 15, capped at 100. From 85 the queue is notify-now, from 65 takedown-queue, else weekly-digest.
- **Access:** the demo tokens are public, and the token check also lets through words such as `constructor`, so do not rely on the roles.
- **Privacy:** the app calls no outside service. A short hash of each raw value is kept for matching, and a guessable value can be found from it.
- **Limits:** a new alert over 16 KB is refused.
- **Data:** held in memory and lost on restart, unless `DB_PATH` names a file. The count of notices sent restarts either way.
- **Tests:** they cover scoring, masking, merging, retries with a fake clock, replay and the HTTP routes.
- **Not included:** real notice delivery and real sign-in.
