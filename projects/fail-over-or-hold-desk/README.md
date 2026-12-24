# Fail Over or Hold Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fail-over-or-hold-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)

One site is failing. The incident lead must decide: move remote access, zero trust, web gateway and WAF services to the standby site, or hold and repair. A standby nobody checked can turn a slow morning into a full outage. This app reads the load balancer configuration of both sites, says which services can move, how many users, and what to fix first.

**Live demo: [fail-over-or-hold-desk-demo.tanglement.dev](https://fail-over-or-hold-desk-demo.tanglement.dev)**

All sites, users, addresses and certificates are invented.

![The decision screen with three options compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fail-over-or-hold-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The advice is to move three services to West and hold the web gateway. **Move everything now** would lose 1,863,122 user-minutes, against 595,440 for repairing in place and 358,788 for the plan.
2. Press **See what stops** Zero trust broker. Its certificate at West has expired, shown with the lines from both configurations. Press **Mark done at** West beside **Copy the valid certificate and key from** East. The finding goes away and the plan changes.
3. Set **Repair at** East in to `20`. With its certificate done, only the broker is still worth moving.
4. Press **Reset sample data**, open **After the cutover** and press **Judge the cutover**. After 10 minutes 480 users are in, where 2,400 were expected. The advice is **Send the waiting users back**.
5. Press **Do this and plan again**. The clock moves to 09:39, and the VPN now stays: at the measured sign-in rate the best move saves 6%, below the 10% bar.

## Screens

| Screen | What it does |
|---|---|
| Decide | Compares the options, decides service by service, shows limits, findings, fixes with commands, the order of work and a work note for the ticket |
| After the cutover | Takes a real reading and compares going on, sending the waiting users back, and backing out |
| Services and configurations | Your own users, rates and limits, both configurations by paste or file, and minutes per fix |

## Why it is built this way

- **The standby is read, not trusted.** A parser follows each virtual server to its pool, address translation, certificates, iRules, WAF policy and VPN lease pool, and quotes the lines behind a finding. Pools chosen inside an iRule are not followed.
- **Room is the smallest known limit.** Servers, lease addresses, licences, connection limits and source ports are turned into users. Doing a fix edits the configuration text and counts again. You type in sessions per server and licences.
- **Signing in again is part of the outage.** Moved users queue at the sign-in rate, so the queue cost grows with the square of the number moved. The plan stops where the next user would wait longer than staying costs. It assumes one steady rate for each service.
- **People are a limit too.** Fixes are shared among the engineers on the bridge, and the planner compares the possible service orders. Tests check it against a full search on 25 random incidents with three services and one engineer.
- **Lost WAF blocking stops a move.** If the primary blocks attacks and the standby does not, the service waits for the fix, or for a named person to accept the risk for at least the length of the repair. The work note records it. If the primary does not block either, the move is allowed with a note.

![A cutover judged from its first ten minutes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fail-over-or-hold-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen, inputs kept in the browser] -->|scenario and both configurations| A[FastAPI]
  A --> C[conf.py: read and edit configuration text]
  C --> K[checks.py: findings, limits, fixes]
  K --> P[plan.py: lowest user-minutes lost]
  P --> R[reading.py: judge a cutover, plan again]
  P --> N[note.py: work note]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Data | None on the server. Each request carries its whole scenario |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or later and Node 22.

```bash
cd web
npm ci
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn holdesk.main:app --port 8080
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** configurations are handled in memory and not stored by the server. The scenario is saved in your browser's local storage until you reset it. Still, leave out keys and passwords.
- **Input:** `bigip.conf` or `tmsh list` text. Certificate dates and the WAF blocking mode need the output of `tmsh list sys file ssl-cert` and `tmsh list asm policy`. A WAF state that cannot be read counts as not blocking.
- **Limits:** six services, and 1.4 million characters for each configuration.
- **Simplified:** one user-minute counts the same in every service. Sign-in rates are per service, not shared. Automap counts as one address. Pools chosen inside an iRule are not followed. The move back is not costed.
- **Commands** are text to review. The app connects to no device and no ticket system.
- **Tests:** costs worked out by hand, each stopping rule with its fix, bad readings, and large or broken pastes.
- **Not included:** sign-in, saved incidents, live device readings.
