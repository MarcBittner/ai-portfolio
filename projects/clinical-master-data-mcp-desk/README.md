# Clinical master data and MCP access desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-master-data-mcp-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-server-555555)](https://modelcontextprotocol.io/)

Three systems spell the same supplier in three ways, and an AI tool that reads them adds up the wrong spend.
This desk groups the records into one approved supplier list, lets AI clients call only the tools
their group is given, and releases an access change only after its tests pass.

**Live demo: [clinical-master-data-mcp-desk-demo.tanglement.dev](https://clinical-master-data-mcp-desk-demo.tanglement.dev)**

All suppliers, people, sites and figures are invented.

![Supplier records from three systems, grouped for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-master-data-mcp-desk/docs/main.webp)

## Try it

1. In section 1, read the last two suppliers. They have the same name and different tax IDs, so they are kept apart and marked **Look before approving**.
2. Press **Approve all safe matches**. Three suppliers become **Golden**.
3. In section 2, sign in as **Marcus, finance analyst**, choose `supplier_spend` and press **Call tool**. Three suppliers come back, with a note that 2 suppliers and $313,000 of spend were left out until approved.
4. Switch to **Priya, clinical operations analyst**, choose `supplier_bank_details` and press **Call tool**. The server refuses.
5. In section 3, press **Run tests** on CHG-119, then **Release**. The first test fails, so the release is refused. **Audit trail** shows the refusals.

## What it does

| Part | What it does |
|---|---|
| Master data | Groups nine records from three systems into five suppliers, for a person to approve |
| AI access | Calls a tool over MCP as one of three people, and shows the request and response |
| Access changes | Three changes, each with its Terraform text, tests, approver and release |
| Audit trail | Approvals, tool calls, test runs, releases and refusals, newest first |

## Why it is built this way

- **Same tax ID joins, same name does not.** Records are grouped by tax ID. A close name with another tax ID gets a warning and is skipped by the button that approves safe matches. The rule trusts the tax ID: in a test, an unrelated name with a matching ID joined the group without a warning.
- **Totals say what they leave out.** The two supplier tools read approved suppliers only, and return the number and spend of the rest. The trial site tool reads its own fixed list, so approvals do not affect it.
- **The server checks the group on each call.** Hiding a tool from the list is not the control: a call to a tool the group lacks is refused and logged. The bearer tokens are fixed demo values that stand in for a sign-in.
- **Test results expire when access changes.** A run is tied to a fingerprint of the access list it tested. If another change is released first, the old run is refused as stale. The fingerprint covers which group has which tool, not the code of the tools.
- **Trial data needs a second person.** The author cannot approve a change that touches it. The approver is picked from a list with no sign-in, and the author can still release a change that does not touch trial data.

![An access change refused because a test failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-master-data-mcp-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Records from three systems] --> G[Group by tax ID]
  G --> A[Person approves]
  A --> L[Approved suppliers]
  C[AI client] -->|MCP and token| M[MCP endpoint]
  M --> P{Group has the tool?}
  P -->|yes| L
  P -->|no| R[Refused and logged]
  X[Access change] --> T[Tests] --> Q[Approver releases]
  Q --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| AI access | MCP over HTTP with JSON answers |
| Matching | Tax ID, with name likeness from the Python standard library |
| State | In memory, one copy per browser tab |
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

- **MCP:** `/mcp` answers `initialize`, `ping`, `tools/list` and `tools/call`. It does not stream. A request without a known token gets status 401 and is not written to the audit trail.
- **Separation rules:** the service desk must not reach any of the three tools, clinical operations must not reach bank details, and two groups must keep the tool they work with. The rules sit in `policy.py`, apart from the changes they judge.
- **Evidence:** a released change offers a JSON file with the author, approver, test results, configuration, Terraform text and audit trail.
- **Audit trail:** each row carries the hash of the row before it. The app does not verify the chain, and a restart clears it.
- **Terraform:** the text is shown for review and is not applied to a directory.
- **State:** the server keeps up to 500 sessions in memory and drops the one unused for longest.
- **Not included:** a language model, a real directory, a warehouse, a database and formal validation of the app itself.
