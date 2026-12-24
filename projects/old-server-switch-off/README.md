# Old server switch-off check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://old-server-switch-off-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react)](https://react.dev/)

For the engineer who has to retire a Windows server. Everyone searches for its name, changes what turns
up and switches it off. Then things stop that knew only its address, or that still held the old setting.
This tool reads the exports such a server and its network can give, finds each use, and says on which day
the server can really go.

**Live demo: [old-server-switch-off-demo.tanglement.dev](https://old-server-switch-off-demo.tanglement.dev)**

The company, its servers and its files are invented.

![The planned Friday does not hold, and what stops on that day](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-server-switch-off/docs/screenshot.png)

## Try it

1. The page says no: 21 things stop on Friday 15 January. A search for the name DC01 finds 9 of 29 uses. Press **Mark all 24 as changed on Mon 11 Jan**.
2. Every setting is changed, and the answer is still no. Office PCs keep the old DNS server until their lease ends, up to 8 days. Press **Load the files from Wed 13 Jan**.
3. Two changes were marked as done, but the new files still show the old server. Open one to see where. Press **Correct the 2 missed, on Thu 14 Jan**.
4. Press **Move the switch-off to Tue 19 Jan**. Now the answer is yes. Press **Download the change plan**.
5. Press **Reset sample data** and choose **takes over 10.20.0.10**. Much of the work goes away, for the price of one cut for everyone.

## What it does

| Part | What it does |
|---|---|
| The answer | Yes, no or not known for the planned day, and the first day that holds |
| Uses | Each place that needs the old server, what stops there, and when it is ready |
| Filters | What a search for the name finds, and what it misses |
| Each use | Old and new value, the command, a check, and the way back |
| Change plan | A Markdown file with the steps in order, the longest wait first |
| Use your own files | Eight boxes for exports, before and after the work |
| What no export shows | What still needs a look on the server itself |

## Why it is built this way

- **A name search is not enough.** The tool follows DNS aliases and addresses to every name of the old server. `files` leads to `dc01`, and `scans` leads to `files`, so one change moves both.
- **Changed is not the same as done.** A DHCP option reaches a device when its lease is renewed, a DNS record when its TTL ends. The full lease counts, because a device can be away until then.
- **A file beats a tick.** If a newer export still shows the old server, the mark does not count. A clean export starts the wait. It does not end it.
- **A missing file is never a yes.** The answer is "not known" until every needed export is there.
- **Rules, not a language model.** The same files always give the same answer, and each finding names its place.

![A change marked as done that the newer file denies](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-server-switch-off/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Exports in the browser] -->|secrets blanked| S[FastAPI]
  S --> R[Eight readers]
  R --> N[Names and addresses of the old server]
  N --> U[Uses, with their waiting time]
  U --> J[Answer for the day]
  J --> P[Change plan]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and readers | Python 3.11, standard library |
| Server | FastAPI, Pydantic |
| Page | TypeScript, React 19, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn switchoff.main:app --port 8080
```

## Technical details

- **Files:** `Export-DhcpServer`, `Get-GPOReport`, a DNS zone file, `Export-NpsConfiguration`, a firewall configuration of `config`, `edit` and `set` lines, a device list as CSV, `Get-WindowsFeature`, and `netdom query fsmo`. UTF-8 and UTF-16 both work.
- **Waiting times:** leases and TTLs come from the files. Counted by assumption: one day until the next sign-in for user policies, two hours for computer policies, 8 hours for a VPN session. Any wait is rounded up to whole days.
- **Devices set by hand:** you say how many days they take.
- **Secrets:** shared secrets are blanked in the browser before a file is sent, and the server leaves out any that remain.
- **Privacy:** files and marks stay in the browser. The server keeps nothing.
- **Limits:** 3 MB a file, 8 MB together, 2,000 uses. XML with a DOCTYPE is refused.
- **Commands:** none is run. Names from files are quoted for PowerShell, so they cannot end the string.
- **Not included:** IPv6, reverse DNS zones, the contents of scripts, a live connection to a server, a site-by-site plan.
