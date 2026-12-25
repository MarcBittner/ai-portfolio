# Live Game Stream Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://live-game-stream-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React_18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A parent films a youth soccer game on a phone, and the family watches from somewhere else. The signal at a field
can be poor. This app lets you break the phone's connection and see what viewers get, what the support desk
should tell them, and how a goal becomes a short clip.

**Live demo: [live-game-stream-desk-demo.tanglement.dev](https://live-game-stream-desk-demo.tanglement.dev)**

The match is invented, the phone is simulated and a script draws the video.

![The live game with the score, the phone's signal buttons and the upload history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-game-stream-desk/docs/main.webp)

## Try it

1. Wait for "Families can see the game." The video plays with the score.
2. Press **Goal: Hawks**. The score changes a few seconds later, when the video reaches that moment. Under **Highlight clips**, press **Play clip** once it appears.
3. Press **Weak signal** and wait 15 seconds. The newest blocks in the upload history change to the `240p` color, and **Tell the family** explains the softer picture.
4. Press **No signal**, wait 15 seconds, then press **Good signal**. The page says viewers are waiting, then recovers. **Game lost to viewers** shows the seconds that were skipped.
5. Press **Compare sender designs**. On the same rough 90 seconds, the adaptive phone loses 0 seconds and the fixed one loses 28.

## What it does

| Part | What it does |
|---|---|
| What viewers see | Plays the live stream with the score, and shows picture quality, upload delay and seconds lost |
| The filming phone | Sets the signal, turns `Adaptive quality` on or off, marks goals, ends the game and starts a new one |
| Last minute of uploads | A block for each two seconds that arrived or was dropped, colored by quality or marked as lost |
| Highlight clips | Joins the blocks that arrived from 8 seconds before the tap to 2 seconds after it |
| Support desk | A sentence to tell the family, and a list of the latest events |
| Replay | Plays what had reached the server |

## Why it is built this way

- **The phone picks a smaller picture when the upload slows.** With `Adaptive quality` on, after the first block it measures how fast the last block went out and picks the largest of three sizes that fits in 80 percent of that speed, or else the smallest. A block still unsent about 12 seconds after filming is dropped. Limit: the phone is a model in code. The comparison replays one fixed 90 second network, so 0 against 28 seconds describes that case only.
- **The score on the video waits for the picture.** The stream carries the time each block was filmed, and the page adds a goal to the score once the video reaches it. A viewer who is behind does not get the score early, though the event list on the same page names the goal at once. Limit: a late tap gives a late score.
- **A clip is cut without re-encoding.** FFmpeg joins blocks that already exist, all from the lowest quality used in that window. Limit: one weak block softens the whole clip. A goal marked just before **End game** may get no clip.
- **The support text is chosen by fixed rules.** They look at whether the game is over, how old the newest arrived block is, whether the last block was lost, its picture size and the signal setting. Limit: there is no data about a viewer's own connection, even where the text says that connection is not the problem.

![The support desk after a lost signal, beside the comparison of two sender designs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-game-stream-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|signal, goals| S[Go server]
  S --> M[Phone and network model]
  M --> P[HLS playlist]
  F[FFmpeg script] --> V[Video blocks in three qualities]
  P --> H[hls.js player]
  V --> H
  H --> B
  S --> C[FFmpeg joins a clip]
  V --> C
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | React 18 and TypeScript, built with Vite |
| Player | hls.js, with the browser's own HLS support as a fallback |
| Video | FFmpeg, H.264 and AAC in two second blocks |
| Tests | Go `testing` and `httptest`, Vitest for the score |

## Run it

Needs Go 1.22 or later, Node 22 and FFmpeg.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/live-game-stream-desk
go test ./...
sh scripts/make-media.sh
cd web
npm ci
npm test
npm run build
cd ..
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Video:** 60 seconds of drawn play, repeated. It does not show your goals.
- **Model:** `internal/stream/sim.go` works out when each block would arrive.
- **Limits:** a game lasts up to 10 minutes, holds 12 goals and takes a limited number of signal changes. The server keeps the newest 200 games and cuts two clips at a time.
- **Data:** each visit starts its own game, held in memory.
- **Tests:** the upload model, the playlist, clip selection, one run through the API routes and score timing. None runs FFmpeg.
- **Not included:** a real camera or upload, live encoding, a content delivery network, sign-in and phone apps.
