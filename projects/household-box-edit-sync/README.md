# Household Box Edit Sync

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://household-box-edit-sync-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shop that sends a recurring box lets customers change it until it is packed. They do that on a phone with bad
signal and on a laptop, while prices and stock move. This app is that "next box" page. It asks when two changes
collide, and it does not charge more than the total the server held when the box was packed.

**Live demo: [household-box-edit-sync-demo.tanglement.dev](https://household-box-edit-sync-demo.tanglement.dev)**

The shop, its items, prices and stock are invented. No payment is made.

![One customer's box on a phone and a laptop, with a question about a change that collided](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/household-box-edit-sync/docs/screenshot.png)

## Try it

1. Press **Phone loses signal, both devices edit**. The two devices now show different totals, $52.75 and $38.30. The phone says that 2 changes wait on it.
2. Press **Phone is back, first reply gets lost**. The phone sends the same change again under the same id. The sponges go through. The detergent was changed on both devices, so the phone asks. Press the button that keeps your 2.
3. Press **Price goes up, lemon soap sells out**. Both devices say what changed, and the total stays at $60.70.
4. Press **Cutoff: pack and charge**. The bill is $60.70. Next to it, the same evening is computed with a plain "last write wins" save, with each thing that would have gone wrong.
5. Now edit freely. Press **Cut the signal**, change the box, press **Pack the box now**, then give the signal back. The late change is offered for box 2 or, after step 4, box 3.

## What it does

| Part | What it does |
|---|---|
| Phone and Laptop | The same page twice, each with its own queue of unsent changes |
| The store | Set the price and stock of each item, pack the box, lose a reply or restart the server |
| What happened | Each change the server answered, each lost reply, and each rebuild |
| Box is packed | What was ordered, sent and charged, next to the "last write wins" result |

## Why it is built this way

- **An edit carries the value it was made on.** The server applies it if the line still has that value, or already has the wanted one. Otherwise the customer picks. Edits to different lines do not collide.
- **A repeated edit counts once.** An edit keeps its id until it is answered, and a known id gets its first answer again. This holds for the 400 operations a box can have before it must be reset.
- **Our price rise and our shortage are ours to pay for.** A line keeps the price the customer agreed to for this box, unless they add more units. A replacement costs no more than the item it replaces. The shipping fee follows what was ordered, not what was left in stock.
- **A restart loses no answered change while the page is open.** Boxes live in the server's memory. The page keeps the journal of operations and brings it back, and the server rebuilds the box from it. Press **Restart the server** to see it.
- **Both sides compute the total from the same cases.** The page shows a total before the server answers, so the rule exists in TypeScript and in Python. One file of hand-worked cases is run by both test suites.

![The bill next to the same evening with a last write wins save](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/household-box-edit-sync/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Phone queue] --> R[Runtime: send, retry, reconnect]
  L[Laptop queue] --> R
  R -->|one operation at a time per device| A[FastAPI]
  A --> D[Rules: apply, quote, pack]
  D --> M[(Box in memory)]
  A -->|answer, box and journal| R
  R --> J[(Journal in the browser)]
  J -->|after a restart| A
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Tests | pytest and Vitest, sharing `contract/cases.json` |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
cd projects/household-box-edit-sync
docker build -t household-box . && docker run -p 8080:8080 household-box
```

```bash
cd projects/household-box-edit-sync
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm test && npm run build && cd ..
python -m uvicorn boxsync.main:app --port 8080
```

## Technical details

- **Privacy:** each browser gets a random box id. There is no sign-in, and the server writes nothing to disk.
- **Tests:** 400 random boxes check that the charge stays at or below the shown total. 300 random evenings with lost requests and replies check that both devices and the server end up equal.
- **Limits:** the journal comes from the browser and is trusted after a restart. A real shop would keep it in a database. Both devices run in one page, so it does not test two real networks. The server keeps at most 500 boxes and drops the one unused for longest.
- **Not included:** accounts, payment, delivery dates, discounts and taxes.
