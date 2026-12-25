# Flight test log viewer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flight-log-divergence-viewer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

When did a test flight stop doing what it was told? This viewer puts telemetry, operator commands and faults on one timeline, notes overdue
acknowledgements, and marks that moment with what happened just before.

**Live demo: [flight-log-divergence-viewer-demo.tanglement.dev](https://flight-log-divergence-viewer-demo.tanglement.dev)**

The flights are invented.

![Timeline of a climb that falls short, with the first divergence marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-log-divergence-viewer/docs/main.webp)

## Try it

1. Open the demo with **Climb that falls short** loaded. A red box gives the time altitude left the command, and the two motor faults before it.
2. Press **Command that never arrived**. The turn command gets no acknowledgement and heading diverges. Then press **Slow loss of airspeed**: no command or fault was logged in the minute before. **Clean flight** shows no divergence.
3. Go back to a flight with a problem and press **Draft with AI**. You get a short model note, or the rules summary and the reason there is no note.
4. Under **Should this detector ship?**, press `single-sample`. The verdict turns to "Block". Press `sustained` to return to "Ship".
5. Under **Try your own log**, delete a line whose kind is "ack" and press **Analyze this log**. The events table gains a "No acknowledgement" row.

## What it does

| Part | What you see |
|---|---|
| Flight buttons | Four invented flights: three with a problem and one clean |
| Timeline | Altitude, airspeed, heading, motor temperature and link signal. For the first three, a shaded band shows the expected range |
| Events | Commands, faults, no-acknowledgement rows and the first divergence, in time order. Rows shortly before it are highlighted |
| Debrief note | A model's wording of the `sustained` detector's finding, checked before it is shown |
| Should this detector ship? | Each detector scored by flight type |
| Try your own log | One JSON object per line. Bad lines are skipped, and up to 20 problems are listed |

## How the AI is kept honest

- **Rules decide what diverged, and the model only words it.** The rules compare measured values with an expected track built from the commands, and the model is asked after a divergence is found. The limit: that track is a simple model of an aircraft.
- **A note has to cite the id D1.** D1 is the divergence. A note is rejected if it does not cite it, cites in square brackets an id that was not sent to the model, or has a run of the digits 0 to 9, with any decimal part, that matches no number in those events. The limits: signs, commas, exponents, other digit scripts and number words can get a wrong figure through, the logic of the claim is not checked, and a pasted log that reuses the id D1 can fool the check.
- **A rejected note is shown with the reason.** You see the rules summary with the reason. The limit: there is not always refused text to open.
- **Detectors are scored on labelled flights.** Each runs on 40 simulated flights and reads "Ship" if it judges each one right. The limit: those flights come from the same simulator as the samples, so the score does not measure accuracy on real flights.

![Events table and the debrief note beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-log-divergence-viewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React timeline in the browser] -->|log text| S[Node HTTP server]
  S --> P[Line parser]
  P --> A[Expected track and divergence rules]
  A --> B
  A -->|events as facts| M[Chat model]
  M --> C[Citation and number check]
  C --> B
  G[Seeded flight simulator] --> E[Detector scorecard]
  E --> B
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node `node:http`, with no runtime dependencies |
| Front end | React, with the timeline drawn as plain SVG, bundled by esbuild |
| Model | An endpoint in the chat completions format, optional |
| Tests | Node's built-in test runner |

## Run it

You need Node 22 or newer.

```bash
cd projects/flight-log-divergence-viewer
npm ci
npm test
npm run eval          # scores for both detectors
npm run build
npm start
```

Then open http://localhost:8080. For model notes, set `LLM_GATEWAY_URL` to the base address of a chat completions service that needs no API key. The app adds `/v1/chat/completions` and sends no key or model name.

## Technical details

- **Expected track:** from the first sample two or more seconds after a command is sent, the expected value heads for its target at up to 2.5 m/s of climb, 0.5 m/s² of airspeed or 3 degrees per second of turn, counting each sample gap in full. Tolerances are 15 m, 2.5 m/s and 12 degrees.
- **Privacy:** a pasted log is sent to the server to be analyzed, and the server code does not write it to disk. When you ask for a note, the events near the divergence go to the model endpoint, along with the caller's IP or forwarded address in an `x-visitor-id` header.
- **Limits:** the response model has no wind, autopilot modes or coupling between axes. Motor temperature and link signal are shown but not checked. Only the first 5,000 lines of a log are read, and a very large request is refused.
