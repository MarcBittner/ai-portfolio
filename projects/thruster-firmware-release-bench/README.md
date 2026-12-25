# Thruster firmware release bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://thruster-firmware-release-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![C](https://img.shields.io/badge/C-A8B9CC?logo=c&logoColor=black)](https://gcc.gnu.org/)

A team building unmanned vehicles has to know whether a firmware change is safe before it
ships, and who may get a copy. This app builds the changed code, tests it against a simulated
thruster motor and blocks the release when a limit is broken.

**Live demo: [thruster-firmware-release-bench-demo.tanglement.dev](https://thruster-firmware-release-bench-demo.tanglement.dev)**

The vehicle, motor, data and people are invented.

![A blocked change with the failed bench limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thruster-firmware-release-bench/docs/main.webp)

## Try it

1. Leave **Acting as** on Firmware engineer, set **Change** to **Faster throttle response** and press **Run CI**. The run is blocked: peak motor current is above 46 A.
2. Set **Change** to **main (no change)** and press **Run CI**. Every check passes, and the build table shows the targets reused.
3. Press **Approve release**. It is refused, because a firmware engineer may not approve.
4. Set **Acting as** to the overseas contractor and press the download button for motor_ctrl. It is refused as export-controlled.
5. Set **Acting as** to **Test engineer** and press **Approve release**. A signed manifest appears, and the audit log lists the attempts.

## What it does

- **Change and settings.** Picks one of six changes and lets you edit four controller settings.
- **Build.** Compiles three C targets, or takes them from a cache.
- **Bench.** Runs a speed step and a fouled propeller case on the simulated motor.
- **Regression tests.** Calls the compiled code and checks what it returns.
- **Release and download.** Approves a passing run and hands out the built files.
- **Audit log.** Shows the newest entries for runs, approvals and downloads.

## Why it is built this way

- **The bench runs the compiled code.** The controller is C, built with gcc and driven by the simulation. The limit: the motor is a numerical model, not hardware.
- **The web app reuses unchanged targets.** The cache key covers sources, headers, compiler flags and compiler version.
- **Runs, approvals and downloads are checked by role.** Each role has a short list of actions, and controlled files also need a U.S. person. The limit: there is no sign-in, so anyone can pick a role or reset the bench.
- **The author cannot approve.** Approval is refused for the role that started the run. The limit: it compares roles, not real people.
- **Log entries are chained.** Each one carries the hash of the one before, and the app checks the chain. The limit: an edit to the newest entry with its hash redone is not caught.

![A refused download in the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thruster-firmware-release-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Pipeline]
  P --> C[gcc build and cache]
  C --> S[Motor simulation]
  C --> T[Regression tests]
  A --> R[Access rules and signing]
  R --> L[Audit log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, plain HTML and JavaScript |
| Firmware | C, built with gcc |
| Signing | An HMAC made by the Python standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and gcc.

```bash
cd projects/thruster-firmware-release-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m benchgate main     # exits 1 when blocked
uvicorn benchgate.api:create_app --factory --port 8080
```

Open http://127.0.0.1:8080.

## Technical details

- **Bench limits.** Overshoot 8%, settle time 1 s, peak current 46 A in the speed step, and recovery overshoot 15% after the propeller is freed.
- **Command line.** `python -m benchgate <change>` accepts main, throttle, windup, quiet, frame and battery.
- **Shared state.** Runs and the audit log are shared by all visitors. **Reset bench** clears them, and so does the next run after 50.
- **Signing.** A new key is made at start and at each reset, so signatures from before cannot be checked.
- **Not included.** Real hardware, real identity, durable storage and key management.
