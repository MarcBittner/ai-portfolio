# An agent that investigates a security alert

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pluggable-alert-investigator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Someone signed in from a new country. Is it a break-in? This app gathers what the connected
security tools recorded, gives a verdict with the evidence, and lists what it cannot see yet.
Connect another tool and the same alert gets a fuller answer.

**Live demo: [pluggable-alert-investigator.demo.tanglement.ai](https://pluggable-alert-investigator.demo.tanglement.ai)**

The people, machines, addresses and events are invented.

![An investigated alert with its verdict and open questions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pluggable-alert-investigator/docs/main.webp)

## Try it

1. Press **ALR-1**. Only the identity provider is connected. Five sign-in prompts were denied and one accepted, so the verdict is "needs analyst".
2. Under **Cloud audit log**, press **Connect**. The verdict turns to "malicious": the new session made an access key and gave itself administrator rights.
3. Under **File storage**, press **Connect**. It adds that 412 files were downloaded from the same address.
4. Press **ALR-2**, then **Connect** under **Endpoint agent**, then **That address is our company VPN**. The verdict is "benign". Press **ALR-3**: the note applies to it too.
5. Under **File storage**, press **See its one file**, then **Send the batch again, changed**. Repeats are ignored and one altered record is set aside with the reason.

## What it does

| Part | What it does |
|---|---|
| Alerts | Three sign-in alerts to replay |
| Integrations | Connects a tool, or sends its records again |
| Verdict | Says malicious, benign or needs analyst, with a next step |
| Findings and timeline | Lists the evidence, with record numbers and times |
| Summary | A short summary of findings, by model or by code |
| Investigation plan | Shows the order of the questions and who chose it |

## How the AI is kept honest

- **Code decides the verdict.** Two signs of takeover mean malicious. Benign needs no such sign, all four tools connected and an analyst's note. The signs are fixed rules for this one kind of alert.
- **The model orders the questions and drafts a summary.** A question for a connected tool that it leaves out still runs.
- **The model summary is checked.** It is rejected if it cites no record id such as `aud-2`, or one that was not collected. Ids written any other way are not checked. A few words that clash with the verdict also reject it. Other wording that clashes can pass.
- **Unconnected tools are named.** Each of the four that is not connected is listed as a question that cannot be answered. A connected tool with no matching record is not listed this way.
- **A note cannot close a takeover.** An alert with a sign of takeover is not marked benign. The words of the note are not read: a note that says "attacker" also counts as vouching.

![The same alert once more tools are connected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pluggable-alert-investigator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Connector files] --> N[Record check]
  N --> S[(SQLite in memory)]
  A --> I[Investigation in code]
  S --> I
  I -->|optional| G[Model gateway]
  G --> K[Order and summary checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Store | SQLite, held in memory |
| Page | One static HTML file with its own script |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional. Without `LLM_GATEWAY_URL`, code orders the questions and writes the summary.

```bash
pip install -e ".[dev]"
python -m pytest -q
uvicorn alertinv.api:app --port 8080   # http://127.0.0.1:8080
```

The gateway request carries no key and no model name.

## Technical details

- **Connectors:** each connector file in `connectors/` says how to read one record. A new file that defines a `CONNECTOR` with a new name is found at start and gets a button. Records it labels as a new source get no question until `agent.py` is changed.
- **Record check:** a record without a required field, with an empty user or an unknown action is set aside with a reason.
- **Repeats:** a record sent again unchanged is not stored twice.
- **Privacy:** the page has no text box. A model, when set, gets instructions, alert details such as the title, questions, verdict or findings, and the session id.
- **State:** the page keeps a session id in the browser tab, and a restart clears the sessions.
- **Data:** four small sources, written in code.
- **Not included:** no action is carried out, and there is no login.
