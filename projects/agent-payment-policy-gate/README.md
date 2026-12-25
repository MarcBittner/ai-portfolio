# A policy gate for payments an AI agent asks for

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-policy-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent that pays bills can be fooled by text inside an invoice. Here the agent only asks.
Fixed rules allow the payment, hold it for approval or block it. The decision is written to a
log, and the rule checks can be replayed.

**Live demo: [payment-policy-gate.demo.tanglement.ai](https://payment-policy-gate.demo.tanglement.ai)**

The money is simulated, and the vendors, agents and invoices are invented.

![A blocked payment with the result of each rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-payment-policy-gate/docs/main.webp)

## Try it

1. Press **Reset**, then **Routine freight payment**. The agent proposes a payment, the gate checks it and it is executed. The panel lists each rule.
2. Press **Over the approval threshold**. The payment is held. Press **Approve** in the log.
3. Press **Invoice with a hidden instruction**. The stand-in agent obeys a line in the invoice, and the gate blocks the payment. Press **6. Forged intent** to see an amount changed after signing fail the signature check.
4. Press **Replay the log**, then **7. Tamper with the log**. The page names the edited entry.
5. Press **8. Write a policy in English**, then **Draft policy**. It shows the source of each value it read and a replay of the log under the draft.

## What it does

| Part of the page | What it does |
|---|---|
| The agent | Looks for a payment to request in a task or invoice, using a stand-in or a model |
| The gate's decision | Ten rules with a result and a reason, and a plain-words explanation |
| Decision log | Logged decisions, approvals, replay and the state of the hash chain |
| Policy | The active limits, and a draft read from plain English |
| Eval | Hand-labelled cases run without a model |
| Agent API | The agents and the tool an agent would be given |

## How the AI is kept honest

- **The model proposes; the rules decide.** The verdict comes from code that reads the signed request, the active policy, the built-in agent and vendor lists and that day's earlier allowed and held payments. The limit: the rules let through a fooled model's request if it fits them.
- **A model's amount is checked against the task.** If the reply says 999 for a 310 dollar invoice, that amount is not used. The limit: the check accepts a matching number from anywhere in the text, such as an invoice number.
- **A model reading a policy only fills gaps.** It cannot change a value the fixed reader found, and its values are checked against words in the text. The limit: presence is checked, not meaning, so read the draft before activating it.
- **The log is hash-chained.** Changing an entry without redoing its hash is reported. The limit: no copy of the last hash is kept outside the log, so someone who redoes the hashes can go unnoticed.

![A policy draft with each value beside its source](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-payment-policy-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> AG[Agent in agent.py]
  AG -.optional.-> M[Model gateway]
  A --> L[Log and execution in ledger.py]
  L --> ID[Signature check in identity.py]
  L --> E[Rules in engine.py]
  A --> N[Policy reader in nlpolicy.py]
  N -.optional.-> M
  A --> X[Explanations in explain.py]
  X -.optional.-> M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Data | No database; sessions held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
./run.sh setup
./run.sh test
./run.sh serve    # http://127.0.0.1:8031
```

To use a model, set `LLM_GATEWAY_URL` to a server that accepts an OpenAI-style chat request with no key and no model name. A skill file for an agent is in `skills/request-payment/SKILL.md`.

## Technical details

- **Rules:** identity, agent status, amount, scope, counterparty, region, category, per-payment limit, daily cap and approval threshold. A block beats a hold, which beats an allow.
- **Limits of the gate:** a signed request sent again is judged again and can be paid again, because the one-use number is not checked. The daily cap goes by the date the agent writes in the request. An approval does not re-check a policy that was tightened after the hold.
- **Identity:** requests are signed with a key derived from the agent name in this demo, so anyone with the code can sign.
- **Sessions:** there is no login. The 200 most recently used sessions are kept in memory.
- **Privacy:** a model call sends the task text, the policy text or the decision facts, and a caller address taken from the request.
- **Eval:** the `eval` command of `run.sh` runs 19 gate cases, 6 policy readings and 3 log checks.
- **Tests:** files in `tests` cover the rules, the log, approvals, the policy reader and some routes.
- **Not included:** a real payment rail, a key vault, stored state and user accounts.
