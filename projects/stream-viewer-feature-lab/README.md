# Stream viewer feature lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stream-viewer-feature-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Viewers on weak connections see frozen video and a chat that falls behind. On Auto, this watch page
lowers picture quality as the connection slows. It also keeps chat going after a break, and shows the
pass or fail checks next to the feature.

**Live demo: [stream-viewer-feature-lab-demo.tanglement.dev](https://stream-viewer-feature-lab-demo.tanglement.dev)**

The stream, the viewer count and the scripted chat messages are invented.

![The watch page with the simulated picture, playback figures and live chat](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stream-viewer-feature-lab/docs/main.webp)

## Try it

1. Watch the figures under the picture. On the starting connection the quality climbs to 1080p.
2. Set **Simulated network** to "Congested (about 0.9 Mbps)". Quality steps down.
3. Choose "Offline". The chat says the connection is lost. The buffered seconds count down, and "Buffering…" appears when they run out, which can take about 30 seconds.
4. Go back to "Good (about 6 Mbps)". In the chat box type a message with www.example.com in it and press **Send**. The reason for the refusal appears above the box.
5. Open **Ticket and checks** and press **Run all checks**. Eight checks run and each shows what it measured.

## Screens

| Screen | What it does |
|---|---|
| Watch page | Simulated picture, quality and network choices, buffer and stall figures, live chat |
| Ticket and checks | The work item, its eight acceptance checks with a button to run each, and notes from four roles |

## Why it is built this way

- **Playback rules are plain functions.** The choice of quality and the start of a stall take a state and a bandwidth and return a new state, so tests can run them without a screen. The limit: the connection is a fixed profile, not a real network.
- **The checks on screen run the same rules.** Four run the playback code in your browser and four run the chat code on the server with a made-up clock. They do not click through the page.
- **A message refused by a chat rule gets a reason.** The rules refuse empty text, more than 200 characters after extra spaces are removed, links (www. or an http or https address), three listed phrases, a second message within 1.5 seconds and a repeat of your own last message within 10 seconds. A message over 2,000 characters gets a general "unavailable" notice instead.
- **Chat picks up after going offline.** The page asks for messages after the last one it has. The limit: one request returns at most the newest 50, so a long break skips older ones, and a message posted just before your own can be missed.

![The eight acceptance checks with their results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stream-viewer-feature-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Player rules] --> W[React page]
  W -->|polls and sends| A[FastAPI]
  A --> R[(Chat room in memory)]
  W --> K[Browser checks] --> P
  W --> A --> S[Server checks]
```

## Stack

| Layer | Choice |
|---|---|
| Screen | React 18 and TypeScript, bundled with esbuild |
| Server | Python 3.11 and FastAPI |
| Data | Messages held in memory |
| Tests | Node's test runner for playback and chat state, pytest for the chat rules and API |

## Run it

Needs Python 3.11 or newer and Node. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
cd web && npm install && npm test && npm run build && cd ..
.venv/bin/uvicorn viewerlab.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **No real video:** the picture is drawn on a canvas. There is no streaming library.
- **Chat:** the page asks for new messages about once a second. No websockets are used. The server keeps the last 500 messages and adds an invented one every 2 seconds.
- **Privacy:** there is no sign-in. The page makes a random id and keeps it in the browser's session storage. Visitors share one chat room.
- **Limits:** the send limit is counted against that id, so a new id starts again. It is not a defence against abuse.
- **Container:** the Dockerfile builds the page and runs it with the server.
