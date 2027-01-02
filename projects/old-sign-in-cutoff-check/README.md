# Old sign-in encryption cut-off check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://old-sign-in-cutoff-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PowerShell](https://img.shields.io/badge/PowerShell-5391FE?logo=powershell&logoColor=white)](https://learn.microsoft.com/powershell/)

For the engineer who looks after the Windows domains of several client firms. A Windows update
ends an old way for servers and devices to prove who they are, and some of them stop without any
warning. This app checks six domains at once and says what stops and what to do first.

**Live demo: [old-sign-in-cutoff-check-demo.tanglement.dev](https://old-sign-in-cutoff-check-demo.tanglement.dev)**

The six firms, their people, servers, devices and figures are made up. No Microsoft or vendor tool
is connected; nothing is changed anywhere.

![One row for each client: what stops, whether a warning stood in the log, and the answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-sign-in-cutoff-check/docs/screenshot.png)

## Try it

1. Press **Check all six clients**. Two can take the update. At three, 9 things stop, and 6 of them gave no warning.
2. Press **Riverside Veterinary** and read the proof for RV-FILESTORE. The directory looks right, and the answer is still not known.
3. Under **What do we do before the update?** choose **Renew them, and try each device first**, then check again. Five clients stand in three waves, and one lab scanner keeps the old encryption by an exception.
4. Press **Summit Print and Sign**. It runs Windows Server 2003 and stays on **Hold**, with an end date and an owner.
5. Press **Take the plan**: who, which night, what first, what to tell the client, the check and the way back.

## What it does

| Part | What it does |
|---|---|
| Menu and button | Three choices of what to do before the update, applied to all six clients |
| Table | For each client: what stops in plain words, the warning, the first step, and Go, Fix first, Not known or Hold |
| Proof | The four facts, log lines, account line, rule with its source, and PowerShell lines |
| Scripts | For a client with changes: the change, the way back and the check afterwards |
| Plan | One page to print or copy for the service desk |
| Show me around, Reset sample data | A four step tour, and back to the first visit |

## Why it is built this way

- **Four facts decide one sign-in.** What the account says it can use, what the domain controller assumes when it says nothing, which keys the account has, and what the asking side offers. `etype.py` picks the ticket and the session key separately, with today's rules and with the new ones. "Stops" means it works today and not then.
- **An empty log is not a clean bill.** Three of the made-up domains have controllers too old to write these warnings. A device that is not Windows keeps its own copy of its key, so the exports cannot tell. The answer is "not known", with the one trial that settles it.
- **A busy log is not an outage.** Many accounts use the old encryption today only because they said nothing. They move over by themselves. The page shows how many were seen and how few stop.
- **The answers were written first.** `data/answer_key.csv` was committed before the checker. The checker never opens it. The page shows the three kinds of wrong answer, counted on the first choice.
- **A second source agrees, within its limits.** A test runs the functions of [Microsoft's encryption type calculator](https://github.com/microsoft/Kerberos-Crypto/blob/main/pages/etype-calc.html) (MIT) over 65,536 combinations, and all agree. The calculator assumes a Windows Server 2025 controller and knows nothing of missing keys. The test reads its bit 0x20 the way the calculator does. It was read before `etype.py` was written, so this is not a blind check.

![The proof for a client: facts, log lines, rule and PowerShell](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-sign-in-cutoff-check/docs/detail.png)

## Who runs it this way

The inputs have the columns of Microsoft's two scripts, `Get-KerbEncryptionUsage.ps1` and `List-AccountKeys.ps1`, opened at [github.com/microsoft/Kerberos-Crypto](https://github.com/microsoft/Kerberos-Crypto). The rules and dates follow these pages, which are linked but could not be opened from the build machine, so check them before relying on a rule:

- [KB 5073381](https://support.microsoft.com/en-us/kb/5073381): dates, events 201 to 209, the value 0x24 for one account.
- [Detect and remediate RC4](https://learn.microsoft.com/en-us/windows-server/security/kerberos/detect-remediate-rc4-kerberos): accounts without newer keys, Windows Server 2003.
- [Supported encryption type bits](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-kile/6cfc7b50-11ed-4b4d-846d-6f08f0812919).

## Architecture

```mermaid
flowchart LR
  G[make_data.py] --> F[CSV exports of six domains]
  F --> E[engine.py and etype.py]
  E --> V[view.py and powershell.py]
  V --> S[server.py] --> B[one HTML page]
  K[answer_key.csv] --> C[score.py] --> V
  E --> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| Server | Python 3.11 standard library, `http.server` |
| Data | CSV and JSON files, made by a script with a fixed seed |
| Scripts | PowerShell: `scripts/collect.ps1` and the ones the app writes |
| Tests | pytest and ruff; node for the calculator; PowerShell's parser when installed |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer. Node and PowerShell are used by some tests and skipped when missing.

```bash
cd projects/old-sign-in-cutoff-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m cutoff
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no upload, no cookie, nothing stored. Each request carries its own choice, so visitors do not affect each other.
- **Limits:** only RC4 and AES with SHA-1 are modelled. Trusts between domains and accounts outside the exports are not checked.
- **Data:** 150 accounts and devices. Trial results and device notes are made up.
- **Tests:** the rule for one sign-in, the written answers, the traps, the choices, the waves, the scripts.
- **Assumptions:** no domain controller has had an update since April 2026. Windows asking sides offer AES. One client's controllers share one hand-set value.
- **Scripts:** they run with `-WhatIf` until you delete one line. They were parsed, and never run against a real domain.
- **Left out:** cloud sign-in rules, people's second factor, a live connection to any domain.
- **Main choice:** read exports. A live connection was not taken, because it would need rights in a client's domain.
- **At ten times the size:** read the logs as a stream into a database, and run one client per job.
- **Legal:** nothing real is held. Real exports name people and machines, so they would stay where the client's data agreement says, and be deleted after the change.
