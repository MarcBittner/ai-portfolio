# Merge gate for agent-written connector changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://connector-agent-merge-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A data team lets AI agents change the code that pulls ad spend into customer dashboards. The
agents write their own tests, and those tests can pass while the money is wrong. This app runs
each change through four checks and shows which ones are safe to merge.

**Live demo: [connector-agent-merge-gate-demo.tanglement.dev](https://connector-agent-merge-gate-demo.tanglement.dev)**

The changes, spend rows, invoices and costs are invented.

![The change queue with gate results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/connector-agent-merge-gate/docs/main.webp)

## Try it

1. Open the page. It shows **Cleared to merge** as 2 of 9, **Blocked** as 7 and **Wrong spend that would ship** as $0.00.
2. Press **Trust agent tests only**. Eight changes now clear, the wrong spend reads $5,278.00, and a red line names six defective changes that would merge.
3. Press **Reset**. In **Change queue**, click the row for CH-102. The **Data contract** evidence says the change loads $3,850.00 while the platform billed $8,150.00.
4. Press **Send back to agent**. Revision 2 passes the four gates, **What changed** shows the diff, and **Cleared to merge** reads 3 of 9.

## What it does

| Part | What it does |
|---|---|
| Summary tiles | Changes cleared and blocked, wrong spend that would ship, and agent cost per mergeable change |
| Merge gates | Switches for unit tests, data contract, security scan and API call budget |
| Change queue | Nine proposed changes with their gate results and a verdict |
| Change detail | Evidence for each gate, and the code that ran or the diff to revision 2 |
| Where to focus this week | Failing gates ranked by misreported spend, then by number of changes, with a suggested decision |

## Why it is built this way

- **A change is judged by what its code does and says.** The server runs the stored transform on test rows and sample rows, and reads its source for the security scan. The code runs inside the server process with no sandbox, so this design suits only code you already trust to execute.
- **Spend is compared with the platform's invoice.** The data contract compares the total with the invoice. One change also carries daily invoice figures, and the days listed there are checked too. A row booked to the wrong campaign passes.
- **The security scan is a short list of patterns.** It flags plain text of 12 or more characters assigned directly to a variable whose name contains token, secret, password or key. It also flags eval, exec, and the word email in the plain arguments of print, debug, info, warning or error. Other forms get through, such as a typed assignment or an email copied into another variable first.
- **API calls have a budget.** The gate counts the campaign name lookups a change has made by the time it returns, and more than two fails it. If the call raises an ordinary error, this gate passes and leaves it to the others.
- **Switching a gate off shows what it was holding back.** A merged change that fails any of the four gates counts as escaped, including a gate that is off. A defect that no gate looks for is not counted.

![A change after being sent back to the agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/connector-agent-merge-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Gate engine]
  D[Sample changes, rows and invoices] --> E
  C[Stored change files] --> E
  E --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python and FastAPI, served by Uvicorn |
| Gates | Plain Python, with the standard ast module for the scan and difflib for diffs |
| Page | One plain HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/connector-agent-merge-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **No model is called.** Revisions are files stored with the app, and only changes with a fix have a second one. **Send back to agent** switches to the stored second revision and runs the gates on it.
- **Privacy:** there is no sign-in. The page sends the gate switches and revision choices in its requests, and the app does not store them. The web server's request log can show them.
- **Agent cost:** an invented figure per change. A second revision counts it twice.
- **Data:** nine changes with sample rows and invoice totals written by hand. Seven first revisions have a defect and two are clean.
- **Limits:** the rows are tiny, the exchange rate and time zone are fixed values, and the gates have not been tried on real connector code.
- **Tests:** the default verdicts, the tests-only case, that stored fixes pass, the web routes, and that the scan flags eval and leaves clean code alone.
- **Not included:** a link to a real code host, running an agent, sandboxed execution, sign-in.
