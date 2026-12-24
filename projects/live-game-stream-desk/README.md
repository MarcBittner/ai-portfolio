# Live Game Stream Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://live-game-stream-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React_18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A parent films a youth soccer game on a phone, and the family watches from somewhere else. The signal at a field
is often poor. This app lets you break the phone's connection and see what viewers get, what the support desk
should tell them, and how a goal becomes a short clip.

**Live demo: [live-game-stream-desk-demo.tanglement.dev](https://live-game-stream-desk-demo.tanglement.dev)**

The match and the teams are invented. The phone and its network are simulated, and the video is drawn by a script.

![The live game with the score, the phone's signal buttons and the upload history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-game-stream-desk/docs/main.webp)

## Try it

1. Wait for "Families can see the game." The video plays, with the score in a corner.
2. Press **Goal: Hawks**. The score changes a few seconds later, when the video reaches that moment. Under **Highlight clips**, press **Play clip** once it appears.
3. Press **Weak signal** and wait 15 seconds. The newest blocks in the upload history change to the `240p` color, and **Tell the family** explains the softer picture.
4. Press **No signal**, wait 15 seconds, then press **Good signal**. The page says viewers are waiting, then recovers. **Game lost to viewers** shows the seconds that were skipped.
5. Press **Compare sender designs**. On the same rough 90 seconds, the adaptive phone loses 0 seconds and the fixed one loses 28.

## What it does

| Part | What it does |
|---|---|
| What viewers see | Plays the live stream with the score, picture quality, delay and seconds lost |
| The filming phone | Sets the signal, turns `Adaptive quality` on or off, marks goals and ends the game |
| Last minute of uploads | One block for each two seconds of video, colored by quality or marked as lost |
| Highlight clips | Cuts a clip from 8 seconds before the tap to 2 seconds after it |
| Support desk | A sentence to tell the family, and a list of what happened |
| Replay | After **End game**, plays the parts of the game that reached the server |

## Why it is built this way

- **The phone lowers quality before it falls behind.** It measures how fast the last block went out and picks a picture size that fits. A block not sent 12 seconds after filming is dropped. Limit: the phone is a model in code. The comparison replays one fixed 90 second network, so 0 against 28 seconds describes that case only.
- **The score follows the video, not the clock.** The stream carries the time each block was filmed, and the page counts a goal once the video reaches it. A viewer who is behind does not see the score first. Limit: the scorer's tap sets the time, so a late tap gives a late score.
- **A clip is cut without re-encoding.** FFmpeg joins blocks that already exist, all from the lowest quality used in that window. Limit: one weak block makes the whole clip soft, and lost blocks leave a jump. A goal marked just before **End game** may get no clip, because its last blocks were never sent.
- **The advice comes from what arrived at the server.** The support text looks at the newest block, its quality and its age. Limit: it knows nothing about a viewer's own connection, so it can only suggest checking it.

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

Needs Go 1.22 or later, Node 22 and FFmpeg. Drawing the video takes about half a minute.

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

- **Video:** 60 seconds of drawn play, repeated for the whole game. The picture does not show the goals you mark.
- **Model:** `internal/stream/sim.go` works out when each block would arrive. The server lists a block in the playlist from that moment.
- **Limits:** a game lasts up to 10 minutes and holds 12 goals. The server keeps the newest 200 games and cuts two clips at a time.
- **Data:** each visit starts its own game, held in memory. A server restart ends it.
- **Tests:** the upload model, the playlist, clip selection, the web routes and the timing of the score. None runs FFmpeg.
- **Not included:** a real camera or video upload, encoding during the game, a content delivery network, sign-in and phone apps.
