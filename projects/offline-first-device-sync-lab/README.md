# Offline Device Sync Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://offline-first-device-sync-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Devices in the field lose their connection, and commands sent to them arrive late, twice or not at
all. This app simulates 120 such devices, so you can cut a region off, watch the waiting commands
pile up, and see what happens when the link comes back.

**Live demo: [offline-first-device-sync-lab.demo.tanglement.ai](https://offline-first-device-sync-lab.demo.tanglement.ai)**

All devices, regions, commands and failures are invented. It is a simulation, with no real hardware.

![The fleet with one region cut off and commands waiting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/offline-first-device-sync-lab/docs/main.webp)

## Try it

1. Press **Reset**, then **Queue command**, then **Tick +5**. 98 devices confirm the command, and the table under **5 · Failures grouped by root cause** shows why some others did not. Devices that have not been online yet are still waiting and have no row there.
2. Press **Cut link** next to "apac", then **Queue command** and **Tick +5**. That region has no device online, and its commands wait.
3. Press **Restore link** and **Tick +20**. The waiting commands go through or are turned down with a reason, and the number waiting returns to 0.
4. Clear the box **idempotent delivery (dedupe by command id)**. This starts a new run. Press **Queue command** and **Tick +20**: "Applied twice" shows 8.
5. Tick the box again and repeat. "Applied twice" stays at 0, and the same 8 repeats appear under "Duplicates suppressed".

## What it does

| Part | What it does |
|---|---|
| Time | Moves the simulation forward by 1, 5 or 20 steps |
| Queue a command | Sends one of three commands to all devices or one region, with a time limit |
| Regions | Shows who is online and what is waiting, and cuts or restores a link |
| Fleet | Shows totals for confirmed, waiting, repeated and delayed work |
| Failures grouped by root cause | Sorts failures into four causes, with the devices and regions they hit |
| Commands | Shows how many devices confirmed, turned down or still wait for each command |

## Why it is built this way

- **A command waits for the device.** Each device has its own queue, so a short cut in a link delays a command. A cut longer than the command's time limit expires it. The queue is in the server's memory, so a restart loses it.
- **A repeated command is not run twice.** A device remembers the number of each command it ran. If the confirmation was lost and the command comes again, it only confirms. This holds while the box is ticked and the device keeps its memory.
- **An old command is not run late.** Each has a time limit, checked before it runs. If a device ran a command and lost the confirmation, the limit can pass before it reconnects. The command is then listed as expired although it did run.
- **Failures are grouped by cause.** The four causes are built into the simulation, so a real fleet would need its own.
- **The same steps give the same run.** Chance comes from a fixed starting number, so you can compare two settings fairly. On a shared copy, another visitor's press changes the run.

![Duplicate suppression switched off, with commands applied twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/offline-first-device-sync-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[Simulated world]
  W --> Q[Queue per device]
  Q -->|link up| D[Device checks]
  D --> K[Confirmed]
  D --> F[Failure with its cause]
  Q -->|link down| Q
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | In memory, no database |
| Simulation | Python standard library |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. No keys and no devices.

```bash
pip install -e ".[dev]"
uvicorn devsync.api:app --port 8080
```

Open port 8080 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Links:** a good link takes 20 commands per session, a thin one 3, and a flaky one 2. A flaky link loses the confirmation in 35% of sends.
- **Causes:** the time limit passed, the device software is too old, its pass had expired, or the link dropped before the confirmation.
- **Device data:** devices also collect small updates while offline and send them at the next contact.
- **Privacy:** there is no login, and the app asks for no personal data. Visitors share one simulation, and **Reset** clears it for everyone.
- **Limits:** a time limit can be 1 to 200 steps. Waiting commands are not saved to disk.
- **Tests:** six tests cover repeatable runs, a cut region, repeated commands, causes, device updates and the web calls. They pass.
- **Not included:** real devices, a message broker, user accounts and lasting storage.
