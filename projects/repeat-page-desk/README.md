# Repeat page desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://repeat-page-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small IT team gets paged for the same things again and again: a full disk, a Mac that stopped
reporting, a door controller that dropped off the network. This app replays a month of such pages with
fixes switched on, and shows which ones a person would still get.

**Live demo: [repeat-page-desk.demo.tanglement.ai](https://repeat-page-desk.demo.tanglement.ai)**

All hosts, people, events and settings are invented.

![Table of repeating IT pages with counts and a fix button on each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repeat-page-desk/docs/main.webp)

## Try it

1. On **Repeat pages**, read the top row: Ubuntu server disk over 90% full fired 11 times, and a person got 11 pages.
2. In that row press **Turn fix on**. The row changes to 2 pages and 8 fixed by itself. Under **Every time it fired**, the server `reports-db` still pages, because its database grew.
3. Press **Turn on every fix**. The counters read 7 pages a person gets, 29 fixed by itself and 2 repeats folded in.
4. Open **Settings changed by hand**. Tick the box in the Okta row and press **Build the change**. It is stopped, because the emergency (break-glass) account would be locked out.
5. Tick **Keep the break-glass account out of the new Okta rule** and press **Build the change** again. A Terraform rule appears with that account excluded.

## Screens

| Screen | What it does |
|---|---|
| Repeat pages | One row per kind of page, with counts, a fix switch, the checks, the fix file and each time it fired |
| Settings changed by hand | Security settings that differ from what is written down, who changed them, and the change that puts them back |

## Why it is built this way

- **In the replay, a fix has one condition.** It counts as fixed only when the recorded fact matches, such as logs being the largest directory. The shown fix files do not test that condition themselves.
- **The rest still reaches a person.** When the condition is not met, the event pages. With that fix on, another one of the same kind, on the same host and less than four hours after that page, is folded into it.
- **Each fix is a file to read.** The page shows Puppet, FortiOS configuration, shell or Python text. The app does not run any of them.
- **One known lockout is stopped.** The Okta change is held back unless the break-glass account is excluded. This is a flag on that one setting, not an analysis of the change.

![Fix for a full disk with each time it fired and what happened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repeat-page-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: index.html, app.js] --> A[FastAPI app]
  A --> E[engine.py: replay and change plan]
  E --> D[data.py: invented events and settings]
  E --> F[fixes folder: files shown for review]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | HTML, CSS and a plain script with no build step |
| Data | Written into `data.py` |
| Model | None |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder. The app is then on port 8000.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/uvicorn repeatpage.app:app --port 8000
```

## Technical details

- **Replay:** the browser sends which fixes are on, and the API replays the events in `data.py`. The server keeps no state between requests.
- **The five kinds of page:** full disk, Mac not checking in, site VPN down, door controller offline and Sophos agent stopped.
- **Changes:** the built text is for review. Nothing is applied to Okta, Google Workspace, Duo, Jamf or Sophos.
- **API:** `GET /health`, `POST /api/replay`, `GET /api/pages/{id}`, `GET /api/settings` and `POST /api/plan`. FastAPI serves its API description at `/docs`.
- **Privacy:** there is no database and no sign-in.
- **Tests:** they cover the replay counts, repeat folding, the lockout stop, unknown ids, and that the Python and shell fix files parse.
- **Not included:** connections to monitoring, device or identity systems, and running a fix. The Puppet, FortiOS and Terraform text is not checked by those tools here.
