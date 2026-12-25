# Usage invoice reconciliation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://usage-invoice-reconciliation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A billing team sends invoices for metered usage, and some are wrong. This app recomputes each
customer's invoice from the raw usage events, shows why the wrong ones differ, checks what an
automated agent asks for against the customer's plan, and shows who pays more after a price change.

**Live demo: [usage-invoice-reconciliation-desk.demo.tanglement.ai](https://usage-invoice-reconciliation-desk.demo.tanglement.ai)**

All customers, usage and prices are invented.

![Six invoices, with the ones that do not match the recomputed amount](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/usage-invoice-reconciliation-desk/docs/main.webp)

## Try it

1. Press **Scan without second pass**. Seven candidates appear, four marked real and three dropped, each with the reason. Press **Scan with second pass** to keep the real ones.
2. Press **Explain this invoice** (Birchwood Robotics is preselected). You see a short explanation, what wrote it, and the invoiced and recomputed amounts.
3. Press the Alder Bank request, **Create 2 more control planes for the payments team.** Read correctly, it is denied: it would pass the Team plan's limit of 5. The Fennel Analytics request to delete every control plane should need a person.
4. Press **Draft the brief**, then **Try sending as an engineer** to be refused, then **Approve and send as finance**. If the brief says the model draft was rejected and finance is refused, press **Draft the brief** again.
5. Press **Run the offline eval**, then **Show the audit chain**.

## What it does

The main screen is one page with five parts.

| Part | What it does |
|---|---|
| Which invoices are wrong, and why? | Invoiced against recomputed amounts, and the scan |
| Explain one tenant's invoice | A short explanation of one customer's difference |
| An autonomous agent calls the platform | Allows, denies or marks a request as needing a person |
| Pricing change | Who pays more on October usage, and the finance send |
| Eval and audit | Scored offline checks and the log of actions |

## How the AI is kept honest

- **Code does the arithmetic.** Money is kept in whole cents. A finding that changes the bill is priced by running the billing engine again with that cause added. On this data the priced findings add up to each gap. The limit: causes are priced one at a time, so two on one customer may not add up.
- **A model explanation is checked before you see it.** The checks look at ids such as E-777, numbers and customer names, and a draft that fails them is replaced by a template. The limit: they are simple pattern matches and do not check meaning, so a wrong claim can pass.
- **The model names the action, code decides.** A reply with no readable JSON object, or an unknown action name, falls back to keyword rules. The limit: a misread request is judged as the model read it, and an oddly shaped reply can cause an error.
- **Sending needs a checked draft and the finance role.** The server refuses a send that names another role, comes before a draft, or follows a draft that failed the name, number or date check. The limit: there is no login, so the caller states the role.

![The scan, with the reason each look-alike was dropped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/usage-invoice-reconciliation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Scanner and second pass in recon.py]
  R --> E[Billing engine in billing.py]
  A --> G[Agent gate in agent.py]
  A --> N[Pricing brief in notice.py]
  R & G & N -.optional text.-> M[Model gateway]
  A --> D[Session desk: send gate and hash chain, in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Data | No database; fixed data in `data.py` |
| Tests | pytest, plus the offline eval |

## Run it

Needs Python 3.11 or newer and Bash. Run these from this folder.

```bash
./run.sh setup
./run.sh test
./run.sh eval      # exits 1 if the gate fails
./run.sh serve     # http://127.0.0.1:8073
```

For model text, set `LLM_GATEWAY_URL` to a server that accepts an OpenAI-style chat request with no key and no model name. Without it, templates and keyword rules are used and the page says so.

## Technical details

- **What the scan looks for:** events with the same customer, metric, quantity and date, a timestamp not written with `+00:00`, a plan change in mid month and control planes above the plan limit. The second pass drops a candidate when the evidence does not support it.
- **Billing:** events with the same customer and idempotency key count at most once. Only events inside October in UTC count.
- **Audit:** explanations, drafts, sends and answered agent requests go into a SHA-256 hash chain. Scans and refused sends are not logged.
- **Privacy:** there is no login. State is held in memory per session. When a model is used, the text goes to the gateway with the first address in `X-Forwarded-For`, or else the connection's address.
- **Limits:** an agent request is cut to 300 characters.
- **Eval:** expected results are in `truth.py`. It does not score model text.
- **Not included:** no metering feed, payments or real messages.
