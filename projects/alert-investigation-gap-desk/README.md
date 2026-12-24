# Alert Investigation Gap Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://alert-investigation-gap-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team lets software look into its alerts first. It then needs to know where that
software falls short, and whether a fix is safe. This app runs alerts through the team's
tools, compares each verdict with an analyst's answer, and replays them all before a change
goes live.

**Live demo: [alert-investigation-gap-desk.demo.tanglement.ai](https://alert-investigation-gap-desk.demo.tanglement.ai)**

All alerts, people, addresses and tool records are invented.

![Alert counts and the table of changes to try](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-investigation-gap-desk/docs/main.webp)

## Try it

The demo may sleep when idle. All visitors share it.

1. Press **Reset demo**. The top row shows 11 / 23 correct and 12 handed to an analyst.
2. In **2. Alert queue**, press ALR-03. It needs an analyst, because the identity provider and the tickets are not connected.
3. Tick **Connect change and travel tickets** and **Close as benign whenever a ticket matches**, then press **Replay all alerts**. It is blocked: ALR-11, a real attack during a change window, would be closed.
4. Untick the close rule and keep the tickets ticked. Also tick **Connect the identity provider**, **Add a playbook for OAuth consent grants** and **Connect the mailbox audit log**. Press **Replay all alerts**, then **Ship to live**. The count is now 22 / 23.
5. Press ALR-03 again. It is now malicious. Press **Approve response**.

## What it does

| Part | What it does |
|---|---|
| Close the gaps | Lists changes to try, with the alerts each one fixes or breaks alone |
| Alert queue | Engine verdict next to the analyst answer for each alert |
| Investigation | Each question asked, the tool that answered, what it found and its weight |

## Why it is built this way

- **A missing tool adds no evidence.** The step is shown as not checked. A case can still close as benign if other findings explain it clearly enough.
- **A ticket does not offset a strong finding.** A finding weighted 4 or more keeps its weight when a ticket matches. Weaker findings can be offset, and the close-on-ticket rule overrides all of it. With tickets connected, a replay blocks that rule.
- **The server replays before it ships.** A change is refused if a correct verdict would change or an attack would be newly missed. The check covers these invented alerts only.
- **The investigation does not read the analyst's answer.** A test flips the answers and checks that the results do not move.

![A replay blocked because a real attack would be closed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-investigation-gap-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> E[engine.py: playbooks, scoring, replay]
  E --> C[connectors.py: seven tool types]
  C --> D[data.py: invented alerts]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One static HTML page |
| Data | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/alert-investigation-gap-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn gapdesk.api:app     # http://127.0.0.1:8000
```

## Technical details

- **Verdicts:** a score of 4 or more is malicious, unless the close-on-ticket rule matched. A score of 0 or less is benign when each step was checked, or at minus 2 or less. Otherwise the alert goes to an analyst.
- **Tool types:** SIEM, endpoint detection, identity, cloud audit, threat intelligence, change tickets and mailbox audit.
- **Alerts:** 23, in four classes. The consent grant class has no playbook until you add one.
- **Shared state:** shipped changes and approvals are shared by all visitors and reset on restart. There is no sign-in.
- **Approve response:** records the approval. Nothing is done to any system.
- **Not included:** real product connections and a language model. The logic is fixed rules, and the timings are simulated.
