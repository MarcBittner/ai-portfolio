# Stage-Safe Switch Changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stage-safe-switch-changes-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

In a studio building, office Wi-Fi, door readers and stage microphones often share the same network switches. One wrong line for a small office request can silence a shoot.
This app reads the Cisco switch configs and the commands you are about to paste. It says what would stop working, corrects the commands where it can, and finds a gap between shoots.

**Live demo: [stage-safe-switch-changes-demo.tanglement.dev](https://stage-safe-switch-changes-demo.tanglement.dev)**

The building, the shoots and the requests are invented.

![A guest Wi-Fi request that would take down eight services](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stage-safe-switch-changes/docs/screenshot.png)

## Try it

1. The page opens on **Guest Wi-Fi in the lounge** at 10:40, with a shoot running. The verdict is red: line 3 takes down 8 services and cuts you off, so the last 4 lines never arrive.
2. Press **Use the corrected commands**. The line now adds VLAN 50 instead of replacing the list, and a forgotten trunk on the office switch is added. The verdict turns amber: wait until 13:30, because the gap at 12:30 is only 10 of the 15 minutes needed.
3. Press **Move the clock to 13:30**. The verdict turns green. Below it is a run sheet with a safety net, the checks to make and a tested undo. **Download run sheet** saves it.
4. Open **Clean-up after the security audit**. One line looks harmless, but stage audio and video stop 4 min 20 s after you paste it.
5. Press **New change** and type your own commands, or open **Building files** and load your own configs.

## Screens

| Screen | What it does |
|---|---|
| Check a change | The verdict, today's shoots, the effect of each line, every service before and after, and the run sheet |
| Building files | Switch configs, cabling, devices, services and shoots, all editable. Mistakes are listed with file and line |

## Why it is built this way

- **Each line is replayed, not searched for bad words.** The app applies one line at a time to a model of the switches and tests every service again. The line where a service fails is the line it blames.
- **It knows when you lock yourself out.** Before each line it checks that your desk still reaches that switch. Once the path is gone, later lines count as never arrived, even one that would have repaired the damage.
- **A correction has to pass the same check.** The app rewrites, leaves out or adds one line, then replays everything. It offers the result only if nothing breaks and the request is met.
- **It does not guess.** A command it does not model gives "needs your own eyes", never a green light.
- **The undo is tested.** It is replayed on the changed switches and must give back exactly the starting state.

![The corrected change, the free gap and the run sheet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stage-safe-switch-changes/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Switch configs, cabling, devices, services, shoots] --> P[Config reader]
  C[Commands to paste] --> R[Line-by-line replay]
  P --> R
  R --> H[Service and lockout checks]
  H --> V[Verdict and free gap]
  H --> X[Correction] --> R
  V --> S[Run sheet and undo]
  A[FastAPI] -->|page files only| B[Browser: runs all of the above]
```

## Stack

| Layer | Choice |
|---|---|
| Page and checks | TypeScript, React 18, built with Vite |
| Server | Python 3.11 and FastAPI, which serves the page and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
docker build -t stage-safe-switch-changes .
docker run -p 8080:8080 stage-safe-switch-changes
# tests
(cd web && npm ci && npm test)
pip install -e ".[dev]" && pytest -q
```

## Technical details

- **Privacy:** configs stay in the browser tab. The page's security policy (`connect-src 'none'`) makes the browser refuse to send data from it, and the server has no route that accepts any. Closing the tab forgets them. Each visitor has their own copy.
- **What it checks:** VLANs, access and trunk ports, native VLAN mismatch, gateways, IGMP snooping and queriers, multicast flooding against port speed, storm control, priority marks, energy-saving Ethernet and power to devices.
- **Time needed:** 5 minutes to paste, 5 to watch when audio or video is touched (otherwise 2), and 5 to undo.
- **The 4 min 20 s** is the default IGMP membership timeout of 260 seconds. A switch with other timers fails sooner or later than that.
- **Tests:** cases worked out by hand for each rule, plus 250 random command mixes that must all undo exactly.
- **Limits:** it reads Cisco Catalyst IOS commands only. Spanning tree, link bundles, access lists, VTP and clock sync (PTP) are not modelled. Config lines it did not read are listed. It does not log in to switches: you paste the commands yourself.
