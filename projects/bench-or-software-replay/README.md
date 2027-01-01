# Bench or software? Finding why a hardware test failed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bench-or-software-replay.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![C](https://img.shields.io/badge/C-A8B9CC?logo=c&logoColor=black)](https://gcc.gnu.org/)

A test failed on real hardware. Is it our software or our test bench? This app plays the run again, changes
one thing at a time, and says who gets it.

**Live demo: [bench-or-software-replay.demo.tanglement.ai](https://bench-or-software-replay.demo.tanglement.ai)**

All data is invented: vehicle, computers, builds, benches and figures.

![A failed run with its answer, evidence and timing picture](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bench-or-software-replay/docs/screenshot.png)

## Try it

1. Keep the run **Sat 02:14** and press **Find the cause**. It reads "Our software: it fails at 6 of 100 moments of the power cut", with the chance that three reruns all pass: 83 in 100.
2. Under **Move the power cut**, drag the slider to 2.1 ms. The backup computer now takes over in time: 33.9 ms. Press **Back to the moment of the red run** to see 43.9 ms again.
3. Choose **Sat 16:52** and press **Find the cause**. The answer is "Both": a slow network switch caused this failure, and the build has its own fault. Press **Download the note**.
4. Choose **Sun 09:30** and press **Find the cause**. The recorder lost records, so the answer is "Cannot tell yet". Press **Reset sample data**.

## What it does

Two computers do the same job. The test cuts power to the one in charge, A. The backup, B, must take over before
the engine valve has gone 40 ms without a command.

| Part | What it does |
|---|---|
| Run picker | Eight failed runs, each with its result in simulation, virtual hardware and on the bench |
| Answer | Bench, software every time, software at some moments, both, or cannot tell |
| Evidence | Three lines: the replay, the bench values against their limits, and all 100 moments |
| Slider and picture | Moves the power cut in 0.1 ms steps and shows messages, counting, takeover and the valve |
| Downloads | A note for the team that gets it, and the recording |
| Weekend line | Bench hours of 24 failed runs, and the repair that gives back most |
| Count | Answers against true causes on 240 runs, beside "run it again" |

## Why it is built this way

**Cause by taking away.** The checker plays the build as recorded, with the bench within its limits, at all
100 moments, and beside the last released build.

**No answer without a match.** The replay must fail again, within 0.2 ms of the bench. A lost record also stops
it, because it looks like a silent computer.

**One compiled logic.** Each build is one small C file, used in every play. The simulation moves the time, so
results repeat.

**Reruns hide narrow faults.** On 240 made-up runs with a known cause, 220 were answered right, 20 were left as
"cannot tell" and none was wrong. Rerunning up to three times passed 108 of 150 real software faults and used 191
bench hours. It wins on passing bench faults: 47 of 70 cleared with no log read. These runs come from the same
simulator, so they show the rule is applied right, not how a real bench behaves.

![The takeover timing with the power cut moved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bench-or-software-replay/docs/detail.png)

## Who runs it this way

| Public source | What it says | What is taken from it |
|---|---|---|
| [NASA NPR 7150.2D, 4.5.8](https://nodis3.gsfc.nasa.gov/displayDir.cfm?Internal_ID=N_PR_7150_002D_&page_name=Chapter4) | Software is validated "on the targeted platform or high-fidelity simulation" | The simulation does not replace the bench |
| [NASA SWE-134](https://swehb.nasa.gov/display/SWEHBVD/SWE-134+-+Safety-Critical+Software+Design+Requirements) | Safety-critical software responds "within the time needed to prevent a hazardous event" | A takeover has a time limit |
| [FoundationDB, simulation testing](https://apple.github.io/foundationdb/testing.html) | A deterministic simulation allows "perfect repeatability of a simulated run, facilitating controlled experiments to home in on issues" | Replaying a run and changing one thing at a time |
| [Google Testing Blog, 2016](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html) | A test can be set to fail only after 3 failures in a row, and real failures in flaky tests get ignored | "Run it again", the habit compared against |
| [CCSDS 133.0-B-2](https://ccsds.org/Pubs/133x0b2e2.pdf) | A packet's sequence count is "continuous (modulo-16384)" | The recording format and how a lost record is found |

## Architecture

```mermaid
flowchart LR
  G[bench.py: stand-in bench] --> P[(Space Packets)]
  P --> R[replay.py: checker]
  R --> E[engine.py: simulation]
  E --> C[build_*.c, compiled]
  R --> T[report.py: answer and note]
  T --> A[FastAPI]
  A --> B[Page]
```

## Stack

| Layer | Choice |
|---|---|
| Flight computers | C, one file per build, loaded with ctypes |
| Simulation and API | Python 3.11, FastAPI, Uvicorn |
| Recording | spacepackets |
| Page | Plain JavaScript and SVG |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 and a C compiler (`cc`).

```bash
cd projects/bench-or-software-replay
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m benchreplay
```

Open http://localhost:8080.

## Technical details

- **Privacy:** the app stores nothing a visitor does. Nothing typed is taken, and no code from a visitor runs.
- **Limits:** there is no flight computer and no bench. The "real bench" is a recording made by a program.
- **Tests:** trap cases. One test removes the true causes; one reads the recording octet by octet.
- **Assumptions:** bench limits are 0.7 ms per message, 0.1 ms clock error and 0.2 ms to lose power. A bench run takes half an hour. All are made up.
- **Blind spot:** records lost after a source's last message leave no gap in its counts.
- **Left out:** a board of all benches, scheduling, a language model and sign-in.
- **Main choice:** replaying the run. Matching it against past failures was the option not taken, since two causes can look the same.
- **At ten times the size:** replays per build would be cached on disk, and recordings read as streams.
- **People's data:** none held.
