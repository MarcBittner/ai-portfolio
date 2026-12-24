# Flight test log viewer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flight-log-divergence-viewer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

After a test flight, the first question is when the aircraft stopped doing what it was told. This viewer puts telemetry, operator commands, acknowledgements and
faults on one timeline and marks that moment, with what happened just before.

**Live demo: [flight-log-divergence-viewer-demo.tanglement.dev](https://flight-log-divergence-viewer-demo.tanglement.dev)**

All flights are invented, for a fictional long-endurance aircraft.

![Timeline of a climb that falls short, with the first divergence marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-log-divergence-viewer/docs/timeline.webp)

## Try it

1. Open the live demo. **Climb that falls short** is loaded. A red box gives the time altitude left the command, and the two motor faults before it.
2. Press **Command that never arrived**. The turn command gets no acknowledgement and heading diverges. Then press **Slow loss of airspeed**: no command or fault was logged before it, and the box says so. **Clean flight** shows none, despite altitude spikes.
3. On a flight with a divergence, press **Draft with AI**. You get a short note with cited events, or the rules summary and the reason. Allow up to a minute.
4. Under **Should this detector ship?**, press **single-sample**. The verdict turns to Block, because noise trips it. Press **sustained** to return to Ship.
5. Under **Try your own log**, delete a line containing `"kind":"ack"` and press **Analyze this log**. The events table gains a "No acknowledgement" row.

## What it does

| Part | What you see |
|---|---|
| Flight buttons | Four invented flights: three with a problem and one clean |
| Timeline | Altitude, airspeed, heading, motor temperature and link signal. A shaded band shows what was commanded, a black line what was measured |
| Events | Commands, faults, missing acknowledgements and divergences in time order. The 60 seconds before the first divergence are highlighted |
| Debrief note | A model's wording of the finding, checked before it is shown |
| Ship check | Each detector scored by flight type, with the median time to flag |
| Your own log | One JSON object per line. Bad lines are reported and skipped |

## How the AI is kept honest

- **The model words the finding and does not make it.** Rules decide what diverged and when. The limit: the note can still be worded badly or suggest a weak next check.
- **A note has to cite the divergence.** It is rejected if it cites an event that is not in the list, or states a number that is not in the facts. The limit: it checks citations and numbers, not whether the sentence follows from them.
- **A failed note is not hidden.** You see the rules summary, the reason, and the rejected text. If no model is set up or it is busy, you see the summary and why.
- **Detector changes are scored first.** Forty labelled flights decide whether a detector ships. The limit: they come from the same simulator the detector was tuned on, so the score guards against regressions and does not measure accuracy on real flights.

![Events table and a checked model note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-log-divergence-viewer/docs/debrief.webp)

## Architecture

```mermaid
flowchart LR
  B[React timeline in the browser] -->|log text| S[Node HTTP server]
  S --> P[Line parser]
  P --> A[Expected track and divergence rules]
  A --> B
  A -->|events as facts| M[OpenAI-compatible model]
  M --> C[Citation and number check]
  C --> B
  G[Seeded flight simulator] --> E[Forty-flight ship check]
  E --> B
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript throughout |
| Server | Node HTTP server with no runtime dependencies |
| Front end | React, with the timeline drawn as plain SVG |
| Model | An OpenAI-compatible endpoint, optional |
| Tests | Node's built-in test runner |

## Run it

You need Node 22 or newer.

```bash
npm ci
npm test
npm run eval          # results by flight type and the ship or block decision
npm run build && npm start
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the AI note.

## Technical details

**Expected track.** Each command takes effect two seconds after it is sent and moves its value at a fixed rate: 2.5 m/s of climb, 0.5 m/s² of airspeed, 3 degrees per second of turn. Tolerances are 15 m, 2.5 m/s and 12 degrees. Heading error wraps through north. The **sustained** detector flags a departure that lasts five seconds, so a single noisy sample does not count.

**Data and privacy.** The sample flights are generated from a seed, so a given seed gives the same log. A pasted log is sent to the server to be analyzed. The app does not write it to disk. When you ask for an AI note, the events taken from the log go to the model endpoint.

**Limits.** The response model has no wind, no autopilot modes and no coupling between axes, so a real aircraft would need rates and tolerances fitted from its own logs. Motor temperature and link signal are displayed but not checked against an expectation. A log is limited to 5,000 lines.
