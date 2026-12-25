# Clinical master data and MCP access desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-master-data-mcp-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Finance, procurement and trial teams can spell the same supplier differently, so spend is easy to add up wrong.
This desk groups the records for a person to approve, limits which tools an AI client can call,
and asks for passing tests before an access change is released.

**Live demo: [clinical-master-data-mcp-desk-demo.tanglement.dev](https://clinical-master-data-mcp-desk-demo.tanglement.dev)**

All suppliers, people, sites and figures are invented.

![Supplier records from three systems, grouped for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-master-data-mcp-desk/docs/main.webp)

## Try it

1. In section 1, read the last two suppliers. They have the same name and different tax IDs, so they are kept apart and marked **Look before approving**.
2. Press **Approve all safe matches**. Three suppliers become **Golden**, which means approved.
3. In section 2, under **Signed in as** choose **Marcus, finance analyst**, under **Tool** choose `supplier_spend`, and press **Call tool**. Three suppliers come back, with a note that 2 suppliers and $313,000 of spend were left out until approved.
4. Switch to **Priya, clinical operations analyst**, choose `supplier_bank_details` and press **Call tool**. The server refuses.
5. In section 3, under CHG-119, press **Run tests**, then **Release**. The first test fails, so the release is refused. The **Audit trail** section lists both refusals.

## What it does

| Part | What it does |
|---|---|
| Master data | Groups nine records from three systems into five suppliers, for a person to approve |
| AI access | Calls a tool over MCP as one of three people, and shows the request and response |
| Access changes | Three changes, each with Terraform text, a test run, an approver and a release button |
| Audit trail | Lists approvals, calls to the tools by the three people, test runs and releases, newest first |

## Why it is built this way

- **A matching tax ID joins records.** Names are not checked when records are grouped, so a wrong tax ID can join two companies. The two Summit suppliers, with different tax IDs, stay apart with a warning. **Approve all safe matches** skips them, though their own **Approve** buttons still work.
- **The supplier tools read approved suppliers.** The spend and bank detail tools also return the number and spend of suppliers left out. The trial site tool reads its own fixed list, so approvals do not change it.
- **The server checks the group before it runs a tool.** In Try it, the bank detail call by clinical operations is refused and logged. This guards the MCP tools, not the data: the page's own API has no sign-in, and `/api/state` returns the supplier records, including masked bank account numbers.
- **Test results expire when another change is released.** A run is tied to a fingerprint of the access list it tested. An older run is then refused as stale. The fingerprint does not cover the code of the tools.
- **A trial data change is refused under its author's name.** The server asks for the quality assurance approver. There is no sign-in, so the author could pick that name. For other changes the server does not check the approver's name.

![An access change refused because a test failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-master-data-mcp-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Records from three systems] --> G[Group by tax ID]
  G --> A[Person approves]
  A --> L[Approved suppliers]
  C[AI client or the page] -->|MCP and token| P{Group has the tool?}
  P -->|supplier tools| L
  P -->|site tool| F[Fixed site list]
  P -->|no| R[Refused]
  X[Access change] --> T[Run tests] --> Q[Release]
  Q -->|new access list| P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one HTML page |
| AI access | MCP over HTTP with JSON answers |
| Matching | Tax ID, with name likeness from the Python standard library |
| State | Held in the server's memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn mdmdesk.api:app --port 8080
```

Then open http://localhost:8080. An MCP client can use http://localhost:8080/mcp with the bearer token `demo-clin`, `demo-fin` or `demo-help`.

## Technical details

- **MCP:** `/mcp` answers `initialize`, `ping`, `tools/list` and `tools/call`.
- **Sessions:** the page keeps a session id for its browser tab. An MCP client that sends none works on a separate copy named `shared`. The server keeps up to 500 sessions and drops the one unused for longest.
- **Separation tests:** the service desk must not reach the three tools, clinical operations must not reach bank details, finance keeps the spend tool and clinical operations keeps the site tool. The rules are in `policy.py`.
- **Evidence:** a released change offers **Download evidence pack**, a JSON file with the author, approver, test results, configuration fingerprint, Terraform text and audit trail.
- **Audit trail:** each row has a hash that also covers the previous row's hash. The app does not verify the chain. **Reset sample data** or a restart clears it.
- **Not included:** a language model, a real directory (the Terraform text is not applied), a warehouse, a database and formal validation of the app itself.
