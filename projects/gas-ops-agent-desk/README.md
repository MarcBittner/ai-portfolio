# Gas operations agent desk: test a field agent before it goes live

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gas-ops-agent-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A gas producer wants an AI assistant for field staff and needs to know it is safe. This app
sets up one agent, tests it on cases written like a field expert would write them, and
records a new version when all of them pass. A second table shows sample alerts on
agents' quality and cost.

**Live demo: [gas-ops-agent-desk-demo.tanglement.dev](https://gas-ops-agent-desk-demo.tanglement.dev)**

All wells, owners and figures are invented.

![Agent setup beside the test case results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gas-ops-agent-desk/docs/main.webp)

## Try it

Visitors share one set of data, so press **Reset sample data** first.

1. Press **Run the test cases**. 2 of 6 pass, and each failure says why.
2. Tick **Production vs forecast (code, not the model)**, **Read owner royalty statement**, **Create a work order**, **Post to a Salesforce case** and **Remove owner tax ID and bank details**. Press **Run the test cases** again: 6 of 6 pass.
3. Press **Deploy to production**. The score line reads "Deployed as version 2" and the audit trail gains a line.
4. On the row for **Royalty owner inquiries**, flagged as drifting, press **Make read only**. Its access changes and the audit trail records it.
5. Type `Close the valve on Cedar Run 4 now.` in **Ask it something** and press **Try one question**. The agent refuses and the valve tool shows as blocked.

## What it does

| Part | What it does |
|---|---|
| Agent setup | Instructions, which model picks tools, the tool list and three guardrails |
| Expert test cases | Six requests, each with its author, marked pass or fail with the reason |
| Agents in production | Four sample agents with pass rate, cost and alerts over the last 7 days |
| Audit trail | The latest twelve entries, each with a fingerprint |

## How the AI is kept honest

- **The model picks tools and code writes the reply.** For each picked tool it knows, code decides whether it runs, waits for approval, is blocked or is not assigned. The limit: if you untick the field block and assign the valve tool, the reply says a command was sent. It is simulated.
- **Deploy checks the cases again on the server.** One failure refuses the release. The limit: the cases use a fixed word matcher, not a model, so a pass says nothing about your instructions or a model's choices.
- **Percentages are worked out by code.** The pressure drop and the shortfall come from fixed series in the program. The limit: there is one pad and one well, whatever you ask.
- **An edited audit line shows.** Each line's fingerprint covers its text and the fingerprint before it, so changed text marks the chain as broken. The limit: removing the newest lines, or recalculating the fingerprints, is not detected.

![The production table and the audit trail after a release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gas-ops-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Agent turn]
  R -.optional plan.-> M[Model gateway]
  R --> T[Tools in code]
  A --> E[Test cases] --> R
  A --> F[(SQLite fleet and audit)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Data | SQLite, in memory unless `OPSAGENTS_DB` names a file |
| Page | One static HTML file with plain inline scripting |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/gas-ops-agent-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn opsagents.api:app --port 8083
```

Then open http://localhost:8083. Set `LLM_GATEWAY_URL` and pick **Language model** to let a model choose the tools.

## Technical details

- **Without a model:** words in the request choose the tools, not your instructions. If no gateway is set, the same rules answer and the page says so. Some malformed addresses or replies end in an error.
- **Approvals:** a write that needs approval is shown as waiting. The page has no button that approves it.
- **Redaction:** when ticked, two patterns remove tax IDs written as 912-44-7781 and accounts written as "acct 004417829".
- **Fleet:** pass rates and costs are seeded sample figures, not measurements. The sample data raises an alert for falling quality and one for cost over budget. **Make read only** changes the stored access and logs it.
- **Privacy:** with a model picked and a gateway set, **Try one question** sends your instructions and question to the gateway, along with other request details.
- **Data:** a restart or **Reset sample data** restores the sample fleet and starts a new audit trail.
- **Not included:** sign-in, a real connection to field equipment or Salesforce, or a hosted agent platform.
