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
2. Press **Use the corrected commands**. The line now adds VLAN 50 instead of replacing the list, and a forgotten trunk on the office switch is added. The verdict turns amber: wait until 13:30, because the gap at 12:30 is only 10 of the 20 minutes needed.
3. Press **Move the clock to** 13:30. The verdict turns green. The run sheet at the bottom has a safety net, the checks to make and a tested undo. **Download run sheet** saves it.
4. Open **Clean-up after the security audit**. Line 3 looks harmless, but stage audio and video stop 4 min 20 s after you paste it.
5. Press **New change** and type your own commands, or open **Building files** and load your own configs.

## Screens

| Screen | What it does |
|---|---|
| Check a change | The verdict, today's shoots, the effect of each line, your services before and after, and the run sheet |
| Building files | Switch configs, cabling, devices, services and shoots, open to edit. Mistakes are listed with file and line |

## Why it is built this way

- **It replays the lines, it does not search for bad words.** The app applies one line at a time to a model of the switches and tests the listed services again. The line where a service fails is the line it blames. It checks only services you list.
- **It knows when you lock yourself out.** Before each line it checks, from the cables you list, that your desk still reaches that switch. Once the path is gone, later lines count as lost, even one that would have repaired the damage.
- **The safety net counts as a risk too.** When a change touches your way in, the run sheet sets a timed restart. The app then looks for a gap clear of shoots that run through that switch, and allows 10 minutes for it to boot. That figure is an assumption.
- **It does not guess at unknown commands.** A command it does not model gives "needs your own eyes" instead of a green light. So does changing a port with a link bundle or access list on it. Other config lines it did not read are only listed.
- **The undo is replayed first.** It runs on the changed model and is compared with the starting state. The page says so if they differ. It has not run on a real switch.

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
```

The tests:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** configs stay in the browser tab. The page has no code that sends them, and the security policy (`connect-src 'none'`) blocks background requests. Closing the tab forgets them. Each visitor has their own copy.
- **What it checks:** VLANs, access and trunk ports, native VLAN mismatch, gateways, IGMP snooping and queriers, multicast flooding against port speed, storm control, priority marks, energy-saving Ethernet and power to devices.
- **Time needed:** 5 minutes to paste, 5 to watch when audio or video is touched (otherwise 2), and 5 to undo or 10 for a restart. These are assumptions.
- **The 4 min 20 s** is the default IGMP membership timeout of 260 seconds. Other timers change it.
- **Tests:** cases worked out by hand for each rule, plus 250 random command mixes that must undo exactly.
- **Limits:** it reads Cisco Catalyst IOS commands only, up to 400 lines at once. Spanning tree, link bundles, access lists, VTP and clock sync (PTP) are not modelled. The sample's guest access list is listed, not tested. You paste the commands yourself.
