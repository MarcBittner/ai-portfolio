# Client escalation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-escalation-powershell-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PowerShell 7](https://img.shields.io/badge/PowerShell-7-5391FE?logo=powershell&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Some IT tickets are too hard for the first people who try them. This desk walks an engineer
through four such tickets: check what is wrong, apply a change the client has agreed to,
check again, and write it up.

**Live demo: [client-escalation-powershell-desk-demo.tanglement.dev](https://client-escalation-powershell-desk-demo.tanglement.dev)**

The firms, people and data are invented, and no real system is touched.

![An escalated ticket with four failed checks and the proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-escalation-powershell-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. In the **Escalation queue**, ESC-4183 is open: a finance lead is not getting wire emails. Read **Already tried**.
2. Press **Run read-only checks**. Four rows read **FAIL**. The mail did arrive, and a mailbox rule sent it outside the firm.
3. Tick **Client has approved this change** and press **Apply in sandbox and re-check**. The rows under **Checks after the change** read **PASS**.
4. Edit **Root cause (edit before closing)** if you like, then press **Close ticket and draft wiki article**. The article lists the checks, the change and a note for the engineer who escalated.
5. Pick ESC-4186 and run its checks. A compliance policy asks for iOS 18.10, while the newest phone has 18.2.

## What it does

| Part | What it does |
|---|---|
| Escalation queue | Four tickets to choose from |
| Already tried | What was done before the ticket was passed up |
| PowerShell that the checks run | Shows the check script for the ticket |
| Proposed change | Shows the change steps, the script and the approval tick box |
| Wiki article and coaching note | The write-up of a closed ticket |

## Why it is built this way

- **The checks and the change are PowerShell scripts you can read on screen.** The limit: the scripts call stand-ins defined in `Sandbox.psm1`, which the screen does not show.
- **The change runs only after the checks have run and approval is ticked.** The server refuses it otherwise. The limit: the tick is the whole approval. No name or sign-in stands behind it.
- **A ticket closes only when the checks pass after the change.** "It seems fixed" is not enough. The limit: the checks look for the faults written into these four tickets.
- **Code builds the article from the recorded check results.** The limit: the root cause is a text box, and only its length is checked. The follow-up and coaching notes were written in advance.

![The checks reading PASS after the approved change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-escalation-powershell-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[worker.py]
  W --> P[PowerShell process]
  P --> S[Sandbox.psm1]
  A --> M[Ticket copies in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later, and PowerShell 7 |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Scripts | A check and a fix script for each ticket, plus `Sandbox.psm1` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later, and PowerShell 7 installed as `pwsh`. From the repository root:

```bash
cd projects/client-escalation-powershell-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m escalation_desk   # then open http://localhost:8080
```

If `pwsh` is not on the path, set `PWSH` to the file.

## Technical details

- **The four tickets:** missing mail, a blocked iPhone, a new analyst with no team drive, and laptops that drop off the network.
- **PowerShell:** one long-running process answers the requests, one at a time. If PowerShell stays silent for 60 seconds, the request fails and the process is stopped. The next request starts a new one.
- **Data:** each ticket carries an invented snapshot of the client's mail, phones, directory or address leases. The scripts read and change a copy of it.
- **Visitors:** the page makes a random ID and keeps it in the browser. Copies are held in memory for up to 200 IDs, told apart by their first 64 characters. A restart clears them. **Reset sample data** clears yours. Calls to the API without an ID share one copy.
- **Closing:** the root cause needs at least 20 characters, not counting spaces at the ends. The request takes at most 2,000.
- **A failed re-check:** if PowerShell fails right after a change, the changed data is kept and the first results can be overwritten. **Reset sample data** starts over.
- **Tests:** they take each ticket through failing checks, the change, passing checks and close. They also cover refusals and keeping two visitors apart.
- **Not included:** sign-in, a connection to a real tenant and a ticketing system.
