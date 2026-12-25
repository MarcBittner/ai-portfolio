# Sensor fleet commands over unreliable Wi-Fi

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-device-fleet-sync-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Health sensors in senior living homes sit on Wi-Fi that drops. A team that sends them a
software or settings change needs to know which sensors got it, which are still waiting and why
some failed. This app simulates that for 120 sensors in five communities.

**Live demo: [care-device-fleet-sync-lab.demo.tanglement.ai](https://care-device-fleet-sync-lab.demo.tanglement.ai)**

The sensors, communities and readings are invented. No real devices or health data are involved.

![The fleet page with communities, counters and failures after commands were queued](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-device-fleet-sync-lab/docs/main.webp)

## Try it

1. Press **Reset**. Choose `set_capture_profile` with target `all`, press **Queue command**, then **Tick +5**. Most sensors acknowledge it and the rest stay under **Commands waiting**.
2. Press **Take network down** on bayview. Choose `rotate_access_policy`, set **valid for** to 60 ticks, press **Queue command**, then **Tick +20**. No bayview sensor is online and its commands wait.
3. Press **Restore network**, then **Tick +20**. The bayview backlog drains and **Offline readings replayed** rises.
4. Read **Failures grouped by root cause**. It shows four causes, each with events, devices and communities.
5. Untick **idempotent delivery**, which starts the fleet again. Queue `set_capture_profile` and press **Tick +20**. **Applied twice** goes above zero.

## What it does

| Part | What it does |
|---|---|
| Time | Moves the simulation forward by 1, 5 or 20 ticks, switches idempotent delivery, or resets |
| Queue a command | Sends one of three changes to the whole fleet or one community, with a validity in ticks |
| Communities | Shows sensors online and commands waiting, and takes a community's network down |
| Fleet | Counts acknowledgements, duplicates, replayed readings and ticks to ack |
| Failures grouped by root cause | One row per cause instead of one line per sensor |
| Commands | Shows how many sensors acked, rejected or still wait for each command |

## Why it is built this way

- **The cloud accepts a command and the sensor collects it later.** The command joins a queue for each target sensor. When a sensor connects it takes up to 20 on a good link, 3 on a thin one and 2 on a flaky one. The limit: queues are in memory and are lost on restart.
- **A redelivered command that is still valid is acknowledged without being run again.** A flaky link can drop after the sensor ran a command and before the ack arrived. The sensor remembers the command id, so the second delivery only acks. The limit: unticking idempotent delivery turns this off.
- **An expired command is not run when a sensor collects it.** It is dead-lettered as ttl_expired. The limit: an offline sensor's command stays waiting, and a command that did run but lost its ack can also be counted as expired.
- **Failures are grouped by root cause.** The causes are an expired command, old firmware, an expired credential and a link drop before the ack. The limit: these are the causes this simulation produces.

![Failures grouped by root cause with their communities](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-device-fleet-sync-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|queue, tick, cut| A[FastAPI app]
  A --> W[Simulated fleet in memory]
  W --> Q[Per-sensor command queues]
  Q -->|collected on connect| D[Simulated sensors]
  D -->|acks and readings| W
  W -->|summary| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Simulation | Python with a seeded `random.Random`, in memory |
| Page | One HTML file with its own styles and script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/care-device-fleet-sync-lab
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn devsync.api:app --port 8000   # open http://127.0.0.1:8000
```

## Technical details

- **Shared state:** the server holds one fleet, so everyone on the live page changes the same one. **Reset** starts it again for all.
- **Repeatable:** the page resets with seed 7. The same actions from a reset give the same numbers, unless someone else acts in between.
- **Readings:** **Offline readings replayed** counts each reading uploaded at a connection, including some recorded while the network was up.
- **Credentials:** a sensor with an expired credential still uploads its readings, gets no command in that connection, and is then refreshed.
- **Ticks:** a tick is a simulation step, not a measured unit of time.
- **API:** includes `/api/state`, `/api/options`, `/api/reset`, `/api/command`, `/api/tick` and `/api/partition`. There is no sign-in.
- **Tests:** they cover determinism, backlog and drain, duplicates on and off, failure groups, replayed readings and the API.
- **Not included:** real devices, a message broker, real firmware updates and storage.
