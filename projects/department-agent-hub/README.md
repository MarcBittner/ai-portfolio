# department-agent-hub

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://department-agent-hub-demo.tanglement.dev

![hub screen with one goal broken into routed tasks](docs/screenshot.png)

A company wants its departments to hand work to AI agents without losing control of money, contracts or confidential data. This hub takes one goal, splits it into tasks, sends each to the right person's agent, stops for a person before anything is paid, signed or sent, and records every step. The company, people and data are invented.

## Try it

1. Press **Reset**, then **Break down goal**. Seven tasks appear. Internal work is done, the deposit and the agreement wait for approval.
2. With **Acting as** on *Raj Mehta*, press **Approve** on **Pay the supplier deposit**. It is refused. Choose *Lena Park* and press **Approve** again: the deposit is paid.
3. Choose *Sam Whitfield* and approve **Sign the pilot agreement**. Under **Approved models**, press **Switch off** on **china-region**: the customer email turns **Blocked**, because no other model may hold China data. Press **Switch on**.
4. Choose *Mia Torres* and approve **Email the delivery schedule to the customer**. All seven tasks are done.
5. Press **Show the MCP reply for "Acting as"**, then **Check the chain** and **Test tampering on a copy**.

## Why it is built this way

- Models and agent platforms are bought, so this is only the layer around them: task routing, permission rules, approval steps and audit. A model is a row in a table and can be swapped without touching the rules.
- The server enforces every rule. The screen and the agent interface call the same code, so an agent cannot approve what a person could not.
- Whoever asked for a goal cannot approve its steps. This is the separation of duties that financial audits expect.
- Departments pass each other status and decisions, not records, so a shared workflow does not become a data leak.

## Technical details

- Python 3.11 and FastAPI, with a plain HTML and JavaScript screen.
- `POST /mcp` answers `initialize`, `tools/list` and `tools/call` (`list_my_tasks`, `approve_task`) as JSON-RPC. It is a subset of MCP, not a full server.
- Audit rows are chained by SHA-256, so an edited row is detected. Export at `/api/audit.csv`.
- Goals come from two fixed playbooks. State is in memory, shared by visitors and lost on restart.
- Tests cover approvals, separation of duties, region and data class routing, cross-department replies, the audit chain and the HTTP and MCP rules.
- Not included: sign-in (the "Acting as" list stands in for it), model calls, connections to real systems.

```sh
docker build -t department-agent-hub . && docker run -p 8080:8080 department-agent-hub
```
