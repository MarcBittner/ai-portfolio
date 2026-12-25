# Support agent go-live suite

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-agent-golive-suite-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer is putting a customer service AI agent live for a client. Each client signs in
differently and names its fields differently, so calls break. This app runs test cases
against the client's setup, shows a refused sign-in or a missing field, and lets the engineer fix it.

**Live demo: [support-agent-golive-suite-demo.tanglement.dev](https://support-agent-golive-suite-demo.tanglement.dev)**

All companies, callers and orders are invented.

![The suite with failing cases for one client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-golive-suite/docs/main.webp)

## Try it

1. Leave **Client** on Harbor Outfitters and press **Run go-live suite**. The banner reads "Not ready: 7 of 9 cases fail."
2. Click the first row, about where an order is. The page shows that the client's system refused the sign-in (401), and every hop the agent took.
3. Set **Sign-in scheme** to bearer and press **Run go-live suite** again. The banner reads "Ready to go live: 9 of 9 cases pass."
4. Press **Download handover file** for the settings, what changed and the results.
5. Change **Client** to Juniper Home and run it. Under **Field mapping** set order status to `fulfilment.state` and order total to `amounts.gross`, then run it again.

## What it does

| Part of the page | What it does |
|---|---|
| Partner deployment | The client's sign-in, webhook, refund limit, queue and field names |
| Case list | Nine cases with pass or fail, and a handover file |
| Case detail | What was sent, each hop and, where one is known, a fix to try |
| Try one message | Send your own message as a caller |
| Agent template | The instructions for each specialist and the client's help articles |

## How the AI is kept honest

- **A model can only choose the specialist.** It is used in **Try one message** when you ask for it, and a different word keeps the choice made by fixed rules. The limit: a wrong choice can still be accepted.
- **Expected results are not read from the settings under test.** Order details and the refund threshold come from the client's records and policy, and the rest is written into the suite. The limit: there are nine fixed cases, so passing them does not prove the setup right.
- **The agent checks who owns an order.** It compares the order's owner with the caller before it reports or refunds. The limit: the protocol endpoint reads orders without that check.
- **The refund step hands an order over the limit to a person.** Code compares the order total with the limit, not a model. The limit: it is the limit in the settings, which may differ from the client's policy.

![A failing case opened with its hops](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-golive-suite/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Router and specialists]
  G --> C[Connector with client settings]
  C --> S[Simulated client systems]
  G -->|optional| M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Model | Optional, set by `LLM_GATEWAY_URL` |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn golivesuite.app:app --port 8080
```

Then open port 8080 on your own computer.

## Technical details

- **Connector:** bearer, API key or basic sign-in, field mapping and HMAC-SHA256 webhook checks. Its tools are `find_customer`, `get_order`, `create_refund` and `open_ticket`.
- **Protocol endpoint:** JSON-RPC at `/mcp/{client}` lists the four tools and calls the two read tools, with the client's correct sandbox settings. It has no sign-in of its own.
- **Model request:** the message is sent with no key and no model name.
- **Tests:** they cover the starting faults and fixed setup of each client, card removal, the model router and the protocol calls.
- **Not included:** a phone or chat channel, stored settings, sign-in for the page or real client systems.
