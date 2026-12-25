# Counsel: money questions answered from your records

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://counsel.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A money assistant that sounds sure can still get a number wrong. Counsel works out the figures
in code, asks a language model to put them into a sentence.
Actions such as flagging a charge wait for a person to approve them.

**Live demo: [counsel.demo.tanglement.ai](https://counsel.demo.tanglement.ai)**

The accounts, transactions and holdings are invented.

![An answer about net worth with the computed figures beside the stated ones](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/counsel/docs/main.webp)

## Try it

1. On the **Copilot** tab, press **Net worth**. The answer arrives with a table comparing the expected dollar figures with those in the sentence, and any record ids the reply cited.
2. Press **Guardrail: stock tip**. The answer is marked "refused" and no model is called.
3. Open **Approvals** and press **Propose: flag suspicious charges**. The proposal waits as pending with the charges it found.
4. Press **✓ Approve & apply (simulated)**. It changes to applied, with a line reading real money moved: false.
5. Open **Data** to add a transaction with **Add**, then ask about that category again. **Reset to sample data** removes what you added. The demo ledger is shared by its visitors.

## Screens

| Screen | What it does |
|---|---|
| Copilot | Ask a question; see the answer, the figure check, cited record ids and which model replied |
| Data | Balances, transactions with filters, and a form to add your own |
| Approvals | Three kinds of proposal: flag charges, set a budget, rebalance |
| Diagnostics | Runs the built-in question set without a model and probes the other routes |
| About | The design rules and stack |

Its keyword matching aims at a named account's balance, net worth, spending by category, unusual charges,
a list of transactions and a straight-line balance projection. Questions are matched by keywords,
so an unfamiliar one can be refused or read as a different question.

## How the AI is kept honest

- **Code computes the figures the model is given.** Plain Python works them out from the ledger. The limit: the table shows headline figures, and some answers have no table.
- **The expected dollar figures are checked.** The sentence's numbers are compared with them to about a cent, and a miss marks the answer "verify mismatch". The limit: an extra or swapped number passes, and answers about unusual charges or transaction lists have no figure to check.
- **Some questions are refused before a model is called.** Keyword patterns catch some wordings, such as "Which stock should I buy?" and "Should I deny loans to women?". The limit: other wordings pass and can be answered. Age is not on the list, and "what shares do you recommend I purchase?" returns a list of transactions.
- **A proposal changes no records, even when approved.** Code builds it, approval only stores a simulated result, and a second decision is refused. The limit: there is no sign-in, so whoever reaches the server can approve.

![The approval queue with an applied proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/counsel/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[Keyword guardrail]
  G --> C[Intent match and computation]
  C --> L[Model router or built-in template]
  L --> V[Citation and figure checks]
  V --> B
  A --> Q[Approval queue in memory]
```

In the automatic and local modes, the page first tries an Ollama server on your own machine and
sends its reply back to be checked. Otherwise the server tries the providers it is configured for,
in this order for automatic mode: Anthropic, OpenAI, Ollama, OpenRouter, then an optional gateway.
The last step of that chain is a built-in template that writes the sentence without a model.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Models | Anthropic, OpenAI, Ollama, OpenRouter or a gateway, each optional |
| Data | Generated from a fixed seed and held in memory |
| Tests | pytest, with ruff for lint |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and a Unix shell. No key is required. From a clone of the repository:

```bash
cd projects/counsel
./run.sh setup
./run.sh test
./run.sh serve
```

Then open port 8025 on your own machine. With no `LLM_MODE` set, `./run.sh eval` scores the built-in question set.

## Technical details

- **Keys:** set `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `OPENROUTER_API_KEY` to use a hosted model. A question and its computed facts may then be sent to that provider.
- **Data:** four accounts and a year of transactions ending on a fixed date, so the untouched sample is the same each time.
- **State:** the ledger and queue reset when the process restarts.
- **Tests:** they cover the computations, the API, the approval queue and hostile input. Separate live smoke checks need a running server.
- **Not included:** sign-in, separate users, stored history and bank connections.
