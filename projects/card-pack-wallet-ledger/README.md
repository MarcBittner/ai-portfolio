# A card pack wallet where each cent is on the books

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://card-pack-wallet-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An app that sells digital packs of collectible cards holds its customers' money. It must not
credit a deposit twice or let the same dollar be spent twice, and it has to agree with the
payment processor. This is a demo of those cases on a double-entry ledger.

**Live demo: [card-pack-wallet-ledger.demo.tanglement.ai](https://card-pack-wallet-ledger.demo.tanglement.ai)**

The money, cards and customers are invented.

![The wallet with its balance check, failure buttons and processor mismatches](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/card-pack-wallet-ledger/docs/main.webp)

## Try it

1. Press **Deposit $50**, then **Rip Starter pack $10**, then **Sell back** on the card you pulled.
2. Press **Duplicate deposit webhook**, **20 buys at once** and **Sell one card 8 times**. Each shows what a balance-only design would do beside this ledger.
3. In the processor section, press **Ask AI for a fix** on the chargeback. Read the proposed journal entry and who proposed it.
4. Press **Approve and post**. The balances and journal at the bottom update. The request for $5,000 has no such button: it is held for a person.

## What it does

| Part | What it shows |
|---|---|
| Your wallet | Balance, pending withdrawal, account balances summed by debit and credit side, and whether the books balance |
| Rip a pack | Deposit, buy, sell back, ship and withdraw |
| Try to break it | Three failure cases run against the real ledger |
| Match the payment processor | Five seeded mismatches: four have a fix to approve, one is held for a person |
| Account balances | Lists the accounts that have entries |
| Latest journal entries | The newest debit and credit lines |

## How the AI is kept honest

- **The model names an action and code computes the money.** The amounts and journal lines come from code: the mismatch and, for a chargeback, the wallet balance. The model's reason is shown, cut at 240 characters, and is not checked. A rejected action's reason is replaced.
- **An action that does not fit the mismatch is rejected.** Code already knows the right action for each type. The rejected action's name is shown, cut at 40 characters, and fixed rules take over.
- **A request resent with the same key is not posted twice while its session lasts.** Deposit, buy, sell, ship and withdraw requests carry a key, and repeating a successful one returns the first result, until the ledger is full. The limit: dropping a session forgets its keys. A refused request is not stored, so a retry of it is tried again. Approving a fix twice does not post it twice.
- **Two buyers cannot spend the same dollar.** A buy or withdrawal takes the database write lock before it reads the balance. This rests on a single SQLite file per session; more database servers would need other locking.
- **Triggers refuse an update or delete on ledger entries.** A fix is a new entry. The limit: a REPLACE statement gets past them, as can anyone with the file.

![A proposed journal entry for a chargeback, waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/card-pack-wallet-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[(SQLite ledger, one per session)]
  A --> R[Reconciliation]
  R --> L
  R -->|break and memo| M[Model gateway, optional]
  M -->|action name and reason| R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Ledger | SQLite, amounts in whole cents, debits positive and credits negative |
| Page | One HTML file with its own styles and script |
| Model | Optional chat gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/card-pack-wallet-ledger
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
./run.sh   # http://127.0.0.1:8080
```

Without `LLM_GATEWAY_URL`, fixed rules propose the action.

## Technical details

- **Privacy:** the browser makes a random session id. The gateway receives fixed instructions and the mismatch type, summary (with the customer's name and amount) and memo, with that id in `x-visitor-id`.
- **Withdrawals:** money moves to a pending account. Only the seeded payout can be confirmed here, through its mismatch. A withdrawal you make stays pending.
- **Fair draws:** the card in a pack is derived from the request key, which the browser chooses when you buy a pack. This is not a fair or secure draw.
- **Approval:** the server can post a fix from an approve request even if no proposal was asked for. There is no sign-in.
- **Limits:** the server keeps the 100 most recently used sessions. The amount field is at most $1,000; failure buttons can move more. Some badly shaped model replies cause a server error.
- **Data:** each new session is seeded with the same activity and processor report.
- **Tests:** retries, concurrent buys, double sales, withdrawals, triggers, failure cases and reconciliation.
- **Not included:** real payments, identity checks and authentication.
