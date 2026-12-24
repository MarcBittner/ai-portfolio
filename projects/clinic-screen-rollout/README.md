# Clinic Screen Rollout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinic-screen-rollout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin 1.9](https://img.shields.io/badge/Kotlin-1.9-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company runs tablets, waiting room screens and check-in kiosks in many clinics. A bad
update must not reach them all, and no update may interrupt a patient. This console updates
six test devices first and then more clinics at each step. It stops when too many devices
fail, and puts the old version back.

**Live demo: [clinic-screen-rollout-demo.tanglement.dev](https://clinic-screen-rollout-demo.tanglement.dev)**

All 240 devices and 8 clinics are invented and simulated.

![A release halted at the pilot clinic, with every updated device restored](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-screen-rollout/docs/main.webp)

## Try it

1. Press **Reset fleet**. Keep release 4.3.0, untick **Lab bench includes an Android 9 device** and press **Start rollout**.
2. Press **Run until a decision**, and the lab bench passes. Press **Approve next ring** and **Run until a decision** again. At the pilot clinic 4 of 24 devices crash. The release halts, and every updated device goes back to 4.2.0.
3. Press **Draft support note with AI**. The small print names the writer and what was checked.
4. Press a square in the grid under **Fleet** to read that device's log, minute by minute.
5. Tick **Lab bench includes an Android 9 device**, press **Start rollout** and **Run until a decision**. The lab bench now catches the fault before any clinic gets it.

## What it does

| Part | What it does |
|---|---|
| Choose a release | Three releases, with how many devices are ready, short of storage or too old |
| Rollout rings | Lab bench, pilot clinic, two more clinics, then everyone else. The lab bench starts at once, and each of the other three waits for an approval |
| Support note | A short text for clinic support staff after a halt |
| Fleet | One square per device, coloured by state, with a filter by clinic |
| Device log | Each step a device took, such as an install held while a patient is in the room |

## How the AI is kept honest

- **The model only writes the note.** Halting and restoring are plain code: a ring halts when more than 3% of its devices fail the health check.
- **The facts come from the rollout.** The model gets the version, the ring, the number of failed devices and the error that the devices logged.
- **The draft is checked.** It must name the version, give the number of failed devices and say they were restored. A draft that only repeats the input fields is refused.
- **There is always a note.** If the draft fails or no model answers, a fixed template is used, and the page says why.
- **Nothing is sent.** The note stays on the page, and the app has no way to send it.

![The support note with its check, and the log of a device that was offline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-screen-rollout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| S[Kotlin HTTP server]
  S --> R[Rollout: rings, limit, approval]
  R --> U[One update agent per device]
  U --> H[Simulated device]
  R -->|halted: the facts| M[Language model]
  M --> C[Check, or fixed template]
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Kotlin 1.9 on JDK 21, with the `HttpServer` class that comes with the JDK |
| JSON | Jackson |
| Page | TypeScript, React 18, bundled with esbuild |
| AI | a chat completions endpoint set in `LLM_GATEWAY_URL`, one that needs no key and no model name |
| Tests | `kotlin.test` on JUnit |

## Run it

Needs JDK 21, Gradle 8.10 and Node 22.

```bash
cd web && npm ci && npm run typecheck && npm run build && cd ..
mkdir -p src/main/resources/static
cp web/index.html web/app.css web/dist/app.js src/main/resources/static/
# optional, for the AI note: export LLM_GATEWAY_URL=https://...
gradle test
gradle run   # opens on port 8080
```

## Technical details

- **Update agent:** it does one step per call and keeps its phase, so a lost connection resumes where it stopped. It skips a device whose Android version is too old.
- **Patients first:** an install waits while the room is in use.
- **Way back:** a device needs free storage for twice the release size, so the old package stays for a rollback.
- **Real devices:** the agent talks to a small `DeviceHost` interface. Its comment names the Android services a real device would use. No Android app is included.
- **Privacy:** the fleet holds no patient data, and the model receives only the facts about the halt.
- **Data:** the fleet is made by fixed rules and kept in memory. Visitors share one rollout, and **Reset fleet** restores it.
- **Checks on calls:** the server accepts only JSON posts, so another site cannot drive the console through a form.
- **Tests:** they cover resume, the held install, both lab setups, a full rollout, skipped devices, the note check and the API.
- **Not included:** sign-in, real device management, and sending the note.
