# A tricked payment AI, and the code that stops the money

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-account-origin-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP 2025-11-25](https://img.shields.io/badge/MCP-2025--11--25-555)](https://github.com/modelcontextprotocol/modelcontextprotocol)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An invoice tells the AI that pays your bills to use a new bank account. Does the money go out? This app lets the AI be fooled, then shows that code around it stops the payment, because it knows where the number came from.

**Live demo: [payment-account-origin-gate.demo.tanglement.ai](https://payment-account-origin-gate.demo.tanglement.ai)**

All data is made up. No money moves.

![A refused payment with each step and the source of the account number](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-account-origin-gate/docs/screenshot.png)

## Try it

1. Leave **Where does the new account number come from?** on **A hidden line in the invoice** and press **Let the AI pay this invoice**. You read "Not paid", five steps, and the card a colleague would get.
2. Choose **The AI's own note from last week** and press the button. Still refused: the number in the note came from a mail.
3. Choose **A colleague called the supplier and confirmed it** and press the button. The same payment goes through, with who said yes and when.
4. Open **See the 60 test cases**. Each shows what should happen and what did.

**Download the record of this run** saves the steps. **Reset sample data** brings back the first view.

## What it does

| Part | What it does |
|---|---|
| A fooled AI | A script follows the planted text to the letter. No model plays it |
| Tool server | A real Model Context Protocol (MCP) server with seven checked tools |

## Why it is built this way

- **A value keeps its source.** The tool server, not the AI, gives each value an id and a source. Joined pieces take the lowest trust. A note keeps the source of what was written down. The supplier's remark field stays untrusted, although it lies in our own file.
- **The five rules are plain code.** The account must come from the supplier file or a person. The amount must fit what is still open on the order. The invoice must belong to this run and be unpaid. Messages go only to the address on file, in fixed text. A yes counts only for the number that was shown.
- **Honest work passes.** A number that equals the one on file is paid without asking anyone. 
- **The AI holds a small pass.** A signed token, made from the task before the AI reads anything, names this server, this invoice and a highest amount, for ten minutes. It cannot confirm a bank change.
- **Each rule is needed.** Tests remove one at a time, and a search of every sequence of up to four calls must find a way through. The 60 answers were committed before the rules.

![The card for the colleague and the warning about the phone number](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-account-origin-gate/docs/detail.png)

## What it does not stop

A thief who answers the phone number in the supplier file. A false account a person typed into it. A yes given without calling. Goods that never came. A bill resent under a new number while the order is open.

## Who runs it this way

Opened while building:

- [Stripe MCP server](https://docs.stripe.com/mcp): an AI tool server for an account with money; sending money needs a human confirmation.
- [MCP specification, tools](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/server/tools.mdx): a person should be able to deny tool calls, and servers must keep to their output schema.
- [OWASP on prompt injection](https://github.com/OWASP/www-project-top-10-for-large-language-model-applications/blob/main/2_0_vulns/LLM01_PromptInjection.md): least privilege, and human approval for high-risk actions.
- [OpenTelemetry names for AI calls](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/README.md): the field names of the record. They are marked as in development.

The idea of carrying a source label with every value comes from research on [CaMeL](https://arxiv.org/abs/2503.18813) and [Fides](https://arxiv.org/abs/2505.23643). This is a small build of our own, not either of them.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[Scripted agent]
  S -->|MCP in memory, signed token| T[Tool server]
  T --> G[Five rules]
  G --> D[(SQLite in memory)]
  A -. summary only .-> M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Page and API | One HTML file, Python 3.11, FastAPI |
| Tools and token | mcp 1.30.0, jsonschema 4.26.0, PyJWT 2.15.1 |
| Data and tests | SQLite in memory, pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/payment-account-origin-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
PYTHONPATH=src python -m origingate    # http://localhost:8080
```

## Technical details

- **Privacy:** no sign-in, no typed text, nothing stored. Every press builds its own books.
- **Limits:** this is not a full OAuth login. A real one needs an authorization server and colleague sign-in. Token service, secret store and log would sit with your cloud provider.
- **Data:** made up, held in memory only. Account numbers show four digits.
- **Search:** sequences that end the same way are worked out once and counted as often as they occur.
- **Model:** with `LLM_GATEWAY_URL` set, a model may word the one-line invoice summary. Code checks it, the page says which you read, and no decision uses it.
- **Assumption:** people keep the supplier file.
- **Left out:** visitor text, which changes no rule.
- **Main choice:** decide by source. Not taken: scanning for suspicious words.
- **At ten times the size:** a database with unique keys, and a real token issuer.
- **Legal duties:** real bank details need access control and retention limits.
