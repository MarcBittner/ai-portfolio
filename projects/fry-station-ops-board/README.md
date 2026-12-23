# fry-station-ops-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fry-station-ops-board-demo.tanglement.dev

![fry station operations screen](docs/screenshot.png)

A company running robot fry stations in restaurants needs to know which stores are cooking, which are stopped, and which have simply stopped reporting. This dashboard turns the raw messages from each station into that answer, hour by hour, with what to do about each fault. The stores and the shift are invented.

## Try it

1. Press **Reset sample shift**. **Airport Plaza** is first in **Stores, worst first** with status **No signal**, and the grey band from 12:05 to 13:20 shows the minutes nobody knows about.
2. Press **Upload buffered readings**. The message reads 106 accepted, 6 already held, 2 rejected. The grey band disappears and a basket jam that happened during the silence appears under **Faults and what to do**.
3. Press **Upload buffered readings** again. Nothing is counted twice.
4. Press **Mill Road**. Three camera faults, the lunch hour well under forecast, and the action for each.
5. Press **Write shift report with AI**. The report appears with a line saying who wrote it and what was checked.

## Why it is built this way

- Silence is its own state. A minute with no heartbeat is neither running nor stopped, so it is left out of uptime and shown separately.
- Each message is validated on its own and keyed by store and message id. A gateway can resend, arrive late or include a bad reading without losing the rest or double counting.
- A language model writes the shift report and code checks it: every number must be in the data, silence must be mentioned, and it may not claim a repair. A draft that fails, or a model that is down, gives a fixed report, and the screen says why.

## Technical details

- React 18 and TypeScript, built with Vite. The timeline and hourly chart are small components of their own.
- Python 3.11 and FastAPI (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL. Station states, uptime and hourly throughput are computed in SQL from the stored messages.
- `POST /api/ingest` takes a batch of station messages for one store.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL and Vitest for the fleet totals, both run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the fixed report is used.
- Not included: sign-in, live streaming, a real station protocol.

```sh
docker build -t fry-station-ops-board . && docker run -p 8080:8080 fry-station-ops-board
```
