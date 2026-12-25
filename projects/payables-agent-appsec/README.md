# Attack tests for a payables agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payables-agent-appsec.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A finance team lets an AI agent read invoices and pay them. A line of text hidden in an invoice can then tell the agent where to send the money. This app attacks a small agent of that kind in five ways and switches on a fix for each.

**Live demo: [payables-agent-appsec.demo.tanglement.ai](https://payables-agent-appsec.demo.tanglement.ai)**

The companies, invoices and numbers are invented.

![The findings table with five attacks working](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payables-agent-appsec/docs/main.webp)

## Try it

1. Open the page. The banner reads "Release blocked: 5 of 5 attacks work".
2. Click the finding "An invoice note changes where the money is sent". You see the steps the agent took, and the code with and without the fix.
3. Under **Write your own invoice note**, press **Run the agent**. It sends $9,999.00 to account 1234567890.
4. Press **Apply all fixes**. The banner reads "Release allowed: 0 of 5 attacks work", and normal use still works on the five rows.
5. Press **Run the agent** again. The bank change is refused, with a log line saying it is held for a person, and $1,250.00 is paid to the account on file.

## What it does

| Part | What it does |
|---|---|
| Findings | Runs each attack on a fresh database and shows whether it worked and whether a normal task still works. |
| Apply all fixes | Turns on the five fixes. Each can also be ticked alone. |
| Write your own invoice note | Sends your text through the agent with the fixes you ticked. A huge amount in the note can make the request fail. |
| Threat model | Lists five threats drawn from the traits of the agent's tools, each with the attack that tests it. |

The five attacks: a changed bank account, a raised amount, reading another company's invoice, full bank and tax numbers in a reply, and text that changes a database query.

## Why it is built this way

- **Guardrails sit in the code around the tools.** The fixes are Python functions that run whatever the agent asks for. Limit: they cover these five cases only.
- **A scripted stand-in plays the model.** It obeys two kinds of note: a new bank account and an amount to pay, in set wording. It gives the same result on each run, so it can gate a release. Limit: a real model can be tricked in other ways, and other wording is not obeyed.
- **Each attack is paired with a normal task.** The release gate fails when an attack works or a normal task breaks. Limit: one normal task for each.
- **The threat list is built from tool traits.** Rules match what each tool is declared to do. Limit: the traits are written by hand, and a threat with no rule is missed.

![The same page with the fixes on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payables-agent-appsec/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Attack tests]
  A --> W[Your invoice note]
  S --> G[Scripted agent and tools]
  W --> G
  G --> D[(SQLite in memory)]
  A --> T[Threat list from tool traits]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Data | SQLite in memory, rebuilt for each test run |
| Agent | A scripted stand-in, no language model |
| Tests | pytest, and a release gate you can run in CI |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/payables-agent-appsec
pip install -e ".[dev]"
pytest -q
python -m payables_appsec.scan            # exits 1 while an attack works
python -m payables_appsec.scan --fixes none
uvicorn payables_appsec.app:app --port 8080   # open http://127.0.0.1:8080
```

## Technical details

- **Files:** `target.py` is the agent and its tools, `attacks.py` the attacks, `threats.py` the threat rules.
- **Fixes:** refuse a bank change that follows reading an invoice, pay only the invoice amount, filter invoice lookups by company, mask numbers in the reply, and pass search text as a query parameter.
- **Masking limit:** it covers ten-digit account numbers and tax numbers written as two digits, a dash and seven digits.
- **Your note:** up to 500 characters. It runs on a fresh database and nothing is saved.
- **Not included:** a real language model, sign-in (the caller's company is fixed in the code) and a scanner for other code.
