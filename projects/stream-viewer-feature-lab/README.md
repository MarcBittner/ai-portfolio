# stream-viewer-feature-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

A live-stream watch page built the way a product team ships a viewer feature: a React and TypeScript front end with adaptive playback and live chat, a small Python chat service, and the acceptance checks that product, design and QA asked for, runnable on the page next to the feature.

The stream, the viewers and the chat are synthetic.

## Try this (about 2 minutes)

1. **Watch.** The page opens on a simulated stream. Quality starts low and climbs one step at a time as the buffer fills, until it reaches 1080p on the good connection. The stats under the picture show the current quality, seconds buffered, connection speed and stall count.
2. **Break the connection.** Set *Simulated network* to *Congested*. Quality steps down to 240p or 360p before the buffer empties, so the picture keeps moving. Set it to *Offline*: the player buffers once, chat shows that it is reconnecting, and both recover when you switch back to *Good*, with chat catching up on the messages it missed.
3. **Choose quality yourself.** Pick 1080p by hand on a congested connection. Auto no longer overrides you, and the stall counter shows what your choice costs.
4. **Use chat.** Send a message. Send two in a row, paste a link, or type a message over 200 characters: each is turned away with a sentence next to the box, and a too-fast message says how many seconds to wait.
5. **Read the ticket.** Open *Ticket and checks*. The ticket lists the problem, the states design planned for, and eight acceptance criteria, each tagged with who asked for it. *Run all checks* runs four in your browser (playback) and four on the server (chat) and shows what each one measured.

## Why it is built this way

- **Rules are small pure functions.** Which quality to play, how the buffer moves and when a stall starts live in `web/src/player.ts`; what chat accepts and when it catches up live in `src/viewerlab/chat.py`. The screens only draw their results, so the rules are easy to test and review.
- **The acceptance checks are the tests, shown.** The page runs the same functions the CI tests run. A criterion product wrote in plain words ("quality steps down before the buffer empties") is a check anyone can click, not a sentence in a document.
- **Every rejection has a reason the viewer can read,** shown beside the input rather than in a toast, because that is what design asked for in the ticket.
- **Honest simulation.** There is no real video: the picture is a canvas drawn at the resolution of the chosen quality, and the network is a deterministic profile. Swapping in a real player changes the code that feeds `stepPlayer` and nothing else.

## Technical details

- Front end: React 18 and TypeScript (strict, `noUncheckedIndexedAccess`), bundled with esbuild. Tests use `node:test` and run on the compiled output: `cd web && npm install && npm test`.
- Playback model: ladder of 240p, 360p, 720p and 1080p at 400, 800, 2500 and 5000 kbps. The bandwidth estimate is the recent average capped at 1.5 times the worst recent sample, and a rung must fit within 80 percent of it. Quality drops straight to what fits, climbs one rung at a time and only with 8 s buffered, and never holds or climbs under 4 s. A stall begins at an empty buffer and ends at 2 s.
- Back end: Python 3.11, FastAPI, standard library only for the chat room. Routes: `GET /health`, `GET /api/chat?after=<id>`, `POST /api/chat`, `GET /api/ticket`, `POST /api/acceptance/{id}`.
- Chat rules: 200 characters, no links, a short blocked-phrase list, one message per 1.5 s per viewer (HTTP 429 with `Retry-After`), identical text refused for 10 s. Polling by last id returns each missed message exactly once.
- Run: `pip install -e '.[dev]' && pytest -q && ruff check src tests`, build the web bundle with `cd web && npm run build`, then `STATIC_DIR=web/dist uvicorn viewerlab.api:app`.
