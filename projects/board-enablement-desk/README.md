# Can this new board ship with Ubuntu?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://board-enablement-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A chip maker sends a new board, and someone has to find out whether Linux will drive it. This
desk lists what each part still needs, such as a driver patch or a firmware file, and ends in a
go or no-go.

**Live demo: [board-enablement-desk.demo.tanglement.ai](https://board-enablement-desk.demo.tanglement.ai)**

The boards, device IDs, Calder drivers and lab numbers are invented.

![The ship gate and the hardware table after a check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/board-enablement-desk/docs/main.webp)

## Try it

1. Leave **Board** on the edge robot controller and **Target release** on kernel 6.8. Press **Check hardware**. The result is NO-GO with 1 of 5 drivers ready.
2. Press **Load lab results**. The network port passes and the other parts cannot run yet.
3. Press **Apply backport** on the three rows that offer it, then **Defer from release** on the camera. The result turns to GO.
4. Set **Board** to the inference server. Press **Check hardware**, **Load lab results**, **Add firmware** and **Apply backport**. The fast adapter misses its speed target until you press **Apply tuning**.
5. Set **Target release** to the newer kernel 6.14. The board is checked again and needs tuning again.

## What it does

| Part of the page | What it does |
|---|---|
| Probe output | The device IDs of the board, which you can edit |
| Ship gate | GO or NO-GO, the blockers, and parts left out |
| Hardware coverage and test plan | Driver, status, next step and test result for each part |
| Files for the build | Patch names and an image package list, as the board needs |

## Why it is built this way

- **Driver matching is a small C program.** It reads a table in the kernel's `modules.alias` format. The limit: the first matching line wins, and the two tables are invented samples.
- **A missing firmware file holds a listed part back until you apply its fix.** The image list names the file for parts kept in the release. The limit: an unlisted device ID that matches a driver pattern has no firmware check and no test, and can pass.
- **A partner driver under a licence off the allowed list is not turned into a package.** If the newer kernel tables hold no driver either, the part blocks until it is left out. The limit: the server accepts leaving out any part, not only that one.
- **The server keeps no state between requests.** Each check carries your choices with it. The limit: reload the page and they are gone.

![A NO-GO result with its blockers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/board-enablement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[C matcher and alias table]
  A --> C[Status per part] --> G[Ship gate]
  C --> F[Build files as text]
  G --> B
  F --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Matcher | C using `fnmatch`, compiled on first use unless `HWMATCH` points to a build |
| Screen | One static HTML page |
| State | Files of sample data, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a C compiler.

```bash
cd projects/board-enablement-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn enable.app:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Privacy:** there is no sign-in. The page sends the probe text and your choices to the server.
- **Limits:** a probe is at most 8000 characters and 40 devices. An unknown board or release is refused.
- **Build files:** they are text. The patch list names patches that have no content here, and it is shown before you apply a backport.
- **Lab results:** they are fixed numbers, and tuning sets a value just past the target.
- **Tests:** pytest covers the matcher, part statuses, the ship gate, the files and the API.
- **Not included:** real kernel tables, package builds and tests on hardware. No model is used.
