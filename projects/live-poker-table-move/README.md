# Move poker tables off a slow server

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://live-poker-table-move.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PokerKit](https://img.shields.io/badge/PokerKit-0.7.9-555555)](https://pypi.org/project/pokerkit/0.7.9/)

One server cannot keep up with Sunday's poker tournament. This app rehearses moving some of its tables to other servers while people play, then counts every hand, chip and click. A table moves to another computer. Nobody changes seats.

**Live demo: [live-poker-table-move.demo.tanglement.ai](https://live-poker-table-move.demo.tanglement.ai)**

The players, chips (play money), traffic and speeds are all made up.

![The answer, the wait after a click and the count before and after the move](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-poker-table-move/docs/screenshot.png)

## Try it

1. Leave **When may a table move?** on **Right now, in the middle of a hand** and press **Move the tables**. It takes a few seconds. You read: move 18 tables, done in 11 seconds, 0 hands lost, and a wait of 0.2 seconds instead of 3.5. Nine clicks were held, the longest 6.7 seconds.
2. Pick **Between two hands** and press the button again. The move takes 2 minutes 23 seconds, and 127 clicks wait more than 2 seconds first.
3. Pick **At the next break (8:55 PM)** and press again. No hand is lost, but 5,372 clicks wait more than 2 seconds.
4. Open **How it is checked**. In 1,000 moves this method lost 0 hands. The usual way lost 741 with a 30 second wait and 172 with a 2 minute wait.

## What it does

| Part | What it does |
|---|---|
| Move the tables | Plays the evening from 8:20 PM, chooses the tables and moves them |
| Drawing | Wait after a click on the slow server, minute by minute, with the 2 second limit |
| Count table | Chips, hands and clicks before and after, each pair marked equal or not |
| Release line | The first quiet hour when new table software could go out |
| For the person on call | Three sentences to copy for next Sunday |
| How it is checked | The 1,000 moves, the method and its sources |
| Show me around, Reset sample data | A four step tour, and back to the first visit |

## Why it is built this way

- **One owner per table, checked by the database.** Each move raises the table's owner number. A SQLite trigger refuses any line with another number, so a slow server that wakes up cannot write into the hand.
- **A click is held, not dropped.** The front door stamps it and gives it to the new server. The turn clock goes by that stamp. Each click has one number, so a repeat is written once.
- **The cards do not change.** The deck order is stored apart from the log before the hand begins. The new server reads the same deck. A hidden card is never sent to the page.
- **The counting code asks no server.** `proof.py` reads only the log and the door's click list. PokerKit plays each moved hand again. Tests plant five faults and it finds all five.
- **The usual way is set up properly.** No new hands on the old server, a wait for the running one, then force. With 2 minutes it matches this method on chips, clicks and longest wait. It loses long hands.

![The count and the 1,000 moves beside the usual way](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-poker-table-move/docs/detail.png)

## Who runs it this way

- [How to do distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html), M. Kleppmann: a fencing token is a number that rises with each new lock holder, and the store rejects a write with an older one.
- [Akka Cluster Sharding, concepts](https://doc.akka.io/libraries/akka-core/current/typed/cluster-sharding-concepts.html): during a handoff, messages for the moving shard are buffered.
- [Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html), M. Fowler: application state can be discarded and rebuilt from the event log.
- [Kubernetes pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): a program gets a grace period before it is killed by force.
- [PokerKit 0.7.9](https://pypi.org/project/pokerkit/0.7.9/): an MIT licensed poker engine.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[api.py]
  A --> E[evening.py: clock, door, mover]
  E --> P[plan.py]
  E --> S[servers.py and engine.py]
  S --> L[(log.py: SQLite)]
  E --> L
  L --> C[proof.py]
  C --> K[PokerKit]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Log | SQLite in memory, a file in the kill test |
| Poker | Own small hand engine, PokerKit to check it. PokerKit 0.7.9 is included unchanged, without its tests, in `src/pokerkit` under its [MIT license](src/pokerkit/LICENSE) |
| Page | Plain HTML, CSS and JavaScript, one SVG drawing |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/live-poker-table-move
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
uvicorn tablemove.api:app --port 8080
```

`python -m tablemove.trials` counts the 1,000 moves again and saves them.

## Technical details

- **Privacy:** no sign-in, no visitor text, nothing stored about visitors.
- **Limits:** one run at a time, about 5 seconds on half a processor, under 256 MB.
- **Data:** invented players from fixed seeds, so each choice repeats exactly. The 1,000 moves are saved with their date.
- **Tests:** a new server process is killed mid-move and restarted; 4,000 hands are compared with PokerKit.
- **Assumptions:** servers answer clicks one at a time, in 0.14 to 0.21 seconds. Quick tables think 4 seconds on average, quiet ones 22, which is slow.
- **Trial pace:** the 1,000 moves use 4 and 8 seconds, so the usual way does not meet too many long hands.
- **Dead server:** in the 1,000 moves it is discarded in code; one test kills a real process.
- **Left out:** real network, real database failover, cheating checks, player forecasts, rotas and release tooling.
- **Main choice:** move mid-hand by rebuilding from the log. Not taken: copying server memory, which a dead server cannot give.
- **Ten times the size:** one log database per group of tables, and a planner that weighs several slow servers.
- **Real data:** hand histories and accounts would be personal data. Where they are held and which duties apply depend on each licence. No rule was read for this demo.
