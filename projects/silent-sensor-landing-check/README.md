# A sensor goes silent in flight: does the software still land safely?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://silent-sensor-landing-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C++17](https://img.shields.io/badge/C%2B%2B-17-00599C?logo=cplusplus&logoColor=white)
![WebAssembly](https://img.shields.io/badge/WebAssembly-654FF0?logo=webassembly&logoColor=white)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Someone has to say whether a new version of an aircraft's software may go to a trial on real equipment.
This page lands a cargo aircraft while its height sensor fails, shows what the software did, and gives that answer from 96 landings.

**Live demo: [silent-sensor-landing-check-demo.tanglement.dev](https://silent-sensor-landing-check-demo.tanglement.dev)**

The aircraft, software versions and figures are made up. It is a simulation in your browser.

![The landing, the software's log and the answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/silent-sensor-landing-check/docs/screenshot.png)

## Try it

1. Press **Run the landing**. The build that waits 500 ms notices late. It touches down at 1.06 m/s and reads **Not ready**.
2. Choose **Waits 200 ms** and press **Run the landing**. The same landing ends softly and reads **Ready for the ground test**.
3. Choose **Waits 200 ms, changed after signing** and press **Run the landing**. The file is refused, the picture stays empty and the changed line is shown.
4. Choose **Waits 60 ms** and press **Run the landing**. It lands softly but gives up 16 of 32 good landings.

## What it does

| Part | What it does |
|---|---|
| Drawing | Height over time: sensor fails, software notices, touchdown |
| The software's log | Each change of state with its time and reason |
| Answer | Ready or not, one reason, both kinds of failure counted apart |
| What this build still misses | For each kind of fault: hard landings, and faults never noticed |

## The sum, worked out by hand

The aircraft comes down at 3.5 m/s and starts slowing 4 m above the pad. It brakes at most 2.5 m/s per second, so braking takes 3.5 x 3.5 / 5 = 2.45 m.
While the software waits for a silent sensor it keeps falling: 0.21 m at 60 ms, 0.70 m at 200 ms, 1.75 m at 500 ms.
Together that is 2.66, 3.15 and 4.20 m. Only the last is more than 4 m, and motors that answer late make it worse.

A short wait has its own price: a pause on a busy data line looks like a dead sensor.

## Why it is built this way

- **One number is wrong in both directions.** In 96 landings, 500 ms gives 2 hard ones, 60 ms breaks off 16 of 32 good ones, and 200 ms gives neither.
- **A silent sensor is the easy fault.** The software also checks a message counter and checksum, the age of each height, and whether the number moves while the motion sensor says the aircraft does.
- **The software cannot peek.** It gets raw 8-byte messages and the clock and returns one speed command. The compiled flight files import nothing, and the true height stays in the bench.
- **Nothing switches back and forth.** States and changes are one table. A returned sensor is believed only after 25 good messages and above 6 m. Slow landing ends only on the ground.
- **Only the signed file starts.** The page takes the SHA-256 of the very bytes it will run and checks an Ed25519 signature over the release list. The build compiles twice, in two folders at two times, and fails unless the bytes match.

![A refused build with the changed line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/silent-sensor-landing-check/docs/detail.png)

## Who runs it this way

These shaped the design. The build machine could not open them; each was read through a search summary.

- [PX4 safety settings](https://docs.px4.io/main/en/config/safety): most failsafes first hold for a set time, and the times are parameters.
- [ArduPilot terrain following](https://ardupilot.org/copter/docs/terrain-following.html): two seconds without terrain data changes the flight mode.
- [AUTOSAR end-to-end protocol](https://www.autosar.org/fileadmin/standards/R24-11/FO/AUTOSAR_FO_PRS_E2EProtocol.pdf): counter, checksum and timeout between control units.
- [Reproducible builds definition](https://reproducible-builds.org/docs/definition/): the same source gives identical files.

## Architecture

```mermaid
flowchart LR
  P[app.js: drawing, log, answer] --> W[worker.js]
  W --> V[verify.js: fingerprint and signature]
  W --> B[bench.wasm: aircraft, sensors, data line]
  B -- 8-byte messages --> F[flight wasm]
  F -- speed command --> B
  S[FastAPI] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Flight software and bench | C++17, no heap, no exceptions, 10 ms cycle, clang to `wasm32` |
| Page | Plain JavaScript, SVG, a web worker, Web Crypto |
| Server | Python 3.11, FastAPI, Uvicorn |
| Build | `scripts/build.mjs`, and `flake.nix` with a pinned compiler |
| Tests | pytest, node, g++ with address and undefined-behavior checks |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11. Tests also use Node 22 and g++. Rebuilding the compiled files needs clang 18 with `wasm-ld`.

```bash
cd projects/silent-sensor-landing-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn silentsensor.app:app --app-dir src --port 8080
```

To rebuild and sign again: `node scripts/build.mjs && node scripts/sign.mjs`. With Nix: `nix build`, then `nix build --rebuild`.

## Technical details

- **Privacy:** no sign-in, cookies or stored visitor data.
- **Limits:** one sensor fault per landing; only vertical motion; air pressure and motion sensor never fail.
- **Data:** `setup.json` gives each limit with its reason, `cases.json` the 96 landings with seeds and right outcomes. Both were written before the flight code.
- **Tests:** native and browser builds agree on all 96; wrong files and lists are refused.
- **Cortex-M4:** the flight part alone compiles to 1.2 kB of code and 1.8 kB of memory (`scripts/cortex-m4.sh`). It needs `memset` and has not run on a board.
- **Assumptions:** sensor and computer share a clock; air pressure is too rough for the movement check, so the motion sensor decides.
- **Weak spot:** the 500 ms touchdowns, 1.06 and 1.16 m/s, are only just over the limit and depend on the made-up motor lag.
- **Not covered:** the page's scripts and public key are not signed.
- **Left out:** sliders, code editing and approvals: the page answers one question.
- **Main choice:** the compiled C++ runs in the browser. Not taken: a server that runs it for each visitor.
- **At ten times the size:** 960 landings still run in the background worker.
- **People's data and legal duties:** no records about people are stored, so none to protect or delete.
