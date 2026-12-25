# Payment ops agent builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-ops-agent-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A payments operations team investigates double charges, matches payouts to the bank, reviews flagged payments and checks new merchants. Here the team writes that work down as a playbook, tests it on solved cases, and then lets an agent work the queue.

**Live demo: [payment-ops-agent-builder.demo.tanglement.ai](https://payment-ops-agent-builder.demo.tanglement.ai)**

The customers, payments and systems are invented.

![A playbook, its test results and the queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-ops-agent-builder/docs/main.webp)

## Try it

1. On **Payment investigation**, press **Run test cases**. It says 3 of 4 pass: under INV-102 the agent would refund a card hold.
2. Under **New rule** pick captured charges, is, 1. Then pick open authorizations, at least, 1. Set then to **Explain the card hold** and press **Add rule at top**.
3. Press **Run test cases** again, which says 4 of 4 pass. Press **Publish agent**.
4. Press **Run agent on the queue**. INV-203 needs approval, because $2,400.00 is over the team limit. Press **Approve action**.
5. Look under **Writes sent to your systems**: a refund for each double charge, none for the card hold. **Write case note** on a case gives a short summary.

## What it does

| Part | What it does |
|---|---|
| Payment investigation | Charged twice or refund missing: refund, explain or hand to a person. |
| Reconciliation | A payout that does not line up with the ledger and the bank. |
| Fraud review | Release a payment, block a card or hand it to a reviewer. |
| Underwriting | Recommend a merchant decision for a person to sign. |

## How the AI is kept honest

- **Rules decide and the model summarises.** The first matching rule in your playbook picks the outcome. Limit: a case no rule matches goes to a person, and a wrong rule that passes its test cases still runs.
- **Publishing needs the tests to pass.** The playbook must pass each solved case as it stands, and an edit after the test blocks publishing until the test runs again. Limit: the solved cases are few.
- **Code limits money and signatures.** A refund or fee over the team limit waits, the limit cannot exceed $500, and card blocks and merchant decisions wait for a person. Limit: there is no sign-in, so a visitor is the person.
- **A model note is filtered.** A note with a new number in digits, or with listed words of denial or opinion that are not allowed, is replaced by a template. Limit: the filter is a word list and can miss other wrong wording.

![The queue after approval, with the writes sent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-ops-agent-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Playbook and tests]
  P --> R[Agent runs the lookups and first rule]
  R --> G[Limits and approval]
  G --> S[Simulated systems]
  R -. case note .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Model | An optional chat-completions gateway, with a template without it |
| Storage | In memory, a workspace per browser tab |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/payment-ops-agent-builder
pip install -e ".[dev]"
pytest -q
uvicorn opsagents.api:app --port 8080     # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a model gateway to have a model write case notes.

## Technical details

- **Tools:** `connectors.py` holds simulated reads for a processor, ledger, bank, support desk and data warehouse. A real deployment would call the customer's systems.
- **Writes:** a write is recorded under the case and operation, so a repeat of it is not recorded again.
- **Privacy:** workspaces are held in memory, up to 200, under an id the browser makes. With a gateway set, the evidence lines for a case are sent to it, without the customer's own message.
- **Tests:** the pytest file covers the failing case, the publish gate, approval, the limit ceiling, tool scope and the note filter.
- **Not included:** real system connections, sign-in, a database, rules with "or".
