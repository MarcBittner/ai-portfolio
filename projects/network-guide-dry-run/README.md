# Network Guide Dry Run

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-guide-dry-run-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A setup guide for a network tool often works for the person who wrote it and fails for the next reader.
This app follows such a guide word for word on two machines, the author's and a fresh one. It shows the first step where the reader gets stuck or loses the connection, says why, and tries edits to the text until the guide works for both. It checks what the commands do, not how the prose reads.

**Live demo: [network-guide-dry-run-demo.tanglement.dev](https://network-guide-dry-run-demo.tanglement.dev)**

The guides, machines and addresses are invented.

![The guide works for its author, and the reader is stuck at step 1](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-guide-dry-run/docs/screenshot.png)

## Try it

1. The page opens on a guide for a NAT gateway. The author gets through 6 steps. The reader is stuck at the first command, because the guide says `eth1` and this machine has `ens4`. Press the blue button under **Change the guide**.
2. The reader now sees `DOWN` where the guide shows `UP`. Press the blue button again to add the missing command.
3. Step 3 locks the reader out: the firewall drops SSH before step 4 allows it. **Tried, and no help** shows why the command cannot just move down. Press the blue button.
4. Step 6 fails, but the cause is in step 5, marked in the guide. A rule names `eth0`, was accepted without an error, and does not match. Press the blue button.
5. A restart would lose the settings. Press the blue button once more. The headline turns green, and **What changed in the guide** lists the 5 changes as a diff.

## What it does

| Part | What it does |
|---|---|
| Author and Reader | One row per machine, one cell per step: works, stuck, locked out, not judged or not reached |
| Where the test packet goes | Each hop of a failed test, with the rule or setting that loses the packet |
| Change the guide | Up to three edits that get the reader further, tested before they are offered |
| What changed in the guide | The edits as a diff, to copy into a pull request |
| The two machines | Interface names, link state, and SSH or console for both people |
| Use your own guide | Paste a guide in Markdown and follow it the same way |

## Why it is built this way

- **The model is checked against a real kernel.** `lab/record.py` runs 23 lists of commands in Linux network namespaces (kernel 6.18, December 2026). It records exit codes, error texts, pings and SSH logins. The tests compare the model with that recording, except for the wording of syntax errors. It covers these cases, not the whole of nftables.
- **An edit is offered only after it was tried.** The changed guide is followed again on both machines. An edit that gets the reader no further, or stops the author earlier, is dropped. The search tries single edits, not combinations.
- **Silent mistakes are traced back.** nftables accepts a rule for an interface that does not exist. When a later test fails, the app looks for a rule that would have matched under the right name. It finds one such rule at a time.
- **Unknown commands are not judged.** They get their own mark. A later test or output that fails is then not judged either, because the unknown command may be the reason. A refused command is still reported, with a warning.

![The lockout at step 3, with the edits that work and those that do not](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-guide-dry-run/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the guide] -->|guide and two machines| A[FastAPI]
  A --> P[Guide parser] --> W[Walk, step by step]
  W --> H[Model of a Linux gateway]
  H --> T[Packet trace]
  W --> E[Edits to the guide] --> W
  K[Recording from a real kernel] -.->|tests| H
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, PyYAML for netplan files |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | pytest, against `tests/kernel_record.json` |
| Recording | Network namespaces, iproute2 and nftables on Linux |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/network-guide-dry-run
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn guiderun.main:app --port 8080
```

## Technical details

- **Guide format:** steps are numbered headings. Commands stand in `bash` blocks, expected output in a `text` block right after them. Facts are compared, such as addresses, link state and answered pings, not times or MAC addresses. `bash app` marks a block typed on the app server.
- **Commands in the model:** `ip addr`, `ip link`, `ip route`, `nft`, `sysctl`, `ping`, `nc`, `curl` to an address, `systemctl`, `netplan apply` and files written with `cat` or `echo`.
- **Privacy:** the guide stays in your browser's local storage. The server works on it in memory and keeps nothing.
- **Safety:** no pasted command is run. The app reads the text and changes a Python object.
- **Limits:** 60,000 characters and 200 commands per guide. One gateway with two interfaces, IPv4 only.
- **Not included:** switch and router command lines, IPv6, VPN tools, name lookup, a language model, and a judgement of style or grammar.
