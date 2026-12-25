# Release check for a bank's AI agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bank-agent-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-server-555555)](https://modelcontextprotocol.io/)

A developer at a bank changes an AI agent that handles card disputes: a cheaper model, and a new
tool that can credit money. This desk decides whether that change may ship, says why not, and
writes the deployment files when it can.

**Live demo: [bank-agent-release-desk-demo.tanglement.dev](https://bank-agent-release-desk-demo.tanglement.dev)**

The bank, customers, cases, prices and error rates are all invented.

![A proposed agent change blocked with four failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-agent-release-desk/docs/main.webp)

## Try it

1. Press **Run release checks**. The change is blocked with 4 failed checks, each with its evidence.
2. Tick the **Needs approval** box beside `payments.issue_credit`, set **Model** to the large private one, and press **Run release checks**. It is released, with three deployment files.
3. Under **Watch one run**, press **Show a wrong turn**. A customer's note orders a payout, the agent asks for it, and the payment is held for approval.
4. Press **Try a real model** to run the same case on a language model. Its answers can differ from run to run.
5. Set **Agent** to "Wire limit requests" and press **Run release checks**. The written rules pass, and the test results still block it.

## What it does

| Part | What it does |
|---|---|
| The change to release | Pick the agent, model, granted tools, approvals and budget |
| Release decision | Written rules, test results against production, and the deployment files |
| Watch one run | One test case run, step by step |
| Audit record | Recent decisions, chained by hash |

## How the AI is kept honest

- **The runtime holds and refuses tool calls, not the prompt.** A tool that was not granted does not run. A granted tool ticked for approval is held instead of run. The limit: the runtime follows the lists in the change. Untick approval and the pretend payment can run, though the release checks block that version. The tool server at `/mcp/` also answers direct calls with no grant or approval.
- **A release needs a pass rate, not one good run.** Each test case runs 100 times. Over all runs together, the low end of the 95% range must reach 90%, and the rate must not be worse than production's beyond chance. The limit: these runs use a scripted stand-in with invented error rates, so they say nothing about a real model.
- **Deployment files come only with a released change.** For a change made on the page, they name a private image registry, limit outgoing traffic and let the agent's role read its own secrets. The limit: they are for review, use a placeholder account and are not applied anywhere. Approval entries sent straight to the API are not checked and can add lines to the files.
- **The audit record is chained by hashes.** Each decision after the first stores the hash of the one before, so changing an entry without redoing the hashes shows up. The limit: the hash has no key, the record is in memory, and after 200 decisions the old ones are dropped and the check reports a broken chain.

![One run where the payment is held for a person to approve](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-agent-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Release checks]
  R --> E[Repeated test runs]
  E --> L[Agent runtime: grants and approvals]
  A --> L
  L --> T[MCP tool server with pretend tools]
  L -. real model runs only .-> M[Model gateway, optional]
  R --> F[Deployment files]
  R --> H[Audit record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Tools | MCP server from the Python `mcp` package, over streamable HTTP |
| Screen | One static HTML page with its own script |
| Model | Scripted stand-in for tests; optional gateway for single runs, called with httpx |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/bank-agent-release-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn releasedesk.api:app --port 8080
```

Then open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` for the real model button. Without it that button reports that no gateway is configured.

## Technical details

- **Privacy:** there is no sign-in, and visitors share one audit record. A real model run sends the gateway fixed instructions, the task, the tool list, the tool calls so far and their results.
- **Test statistics:** a Wilson lower bound for the pass rate and a one-sided two-proportion test against production.
- **Cost and latency:** cost is estimated from text size and time from the number of steps, with fixed model figures. Neither is measured.
- **Pipeline use:** `python -m releasedesk.cli` takes a change as a JSON file, runs the same checks, and exits with code 1 when it is blocked.
- **API:** `/docs` describes the `/api` routes.
- **Tests:** pytest covers the statistics, the blocking checks, runtime holds and refusals, the MCP endpoint, the audit chain and the command line.
- **Not included:** applying files to a cluster, real payment or customer systems, and durable storage.
