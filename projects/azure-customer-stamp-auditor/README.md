# Customer stamp auditor: is each customer's cloud environment really separate?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://azure-customer-stamp-auditor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Some platforms give each customer its own Azure environment, called a stamp. This tool audits
a described fleet of stamps, drafts a new one and walks through a regional failover. It is for
the people who run such a platform and answer security reviews.

**Live demo: [azure-customer-stamp-auditor.demo.tanglement.ai](https://azure-customer-stamp-auditor.demo.tanglement.ai)**

Customers, ids and figures are invented.

![Audit results for a five-customer fleet with the findings listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-customer-stamp-auditor/docs/main.webp)

## Try it

1. Press **1. Audit the five-customer fleet**. You see 5 stamps, 13 findings, 7 of them high, and one clean customer.
2. Press **2. Explain the shared-key finding**. A short text appears with a "Written by:" line.
3. Press **3. Stamp a new customer**, then **Add to the fleet above**. The new stamp has no findings and the fleet now counts 6.
4. Press **4. Drill a failover**. One customer's recovery takes 190 minutes against 120. Automating two manual steps still leaves 135.
5. Press **5. Eval** to run the built-in fault test.

## What it does

| Part | What it does |
|---|---|
| Audit | Lists findings with severity, reason, fix and control family |
| Fleet box | Holds the fleet as JSON that you can edit and audit |
| Explain | Words one finding for a security reviewer, an architect or the on-call team |
| Stamp a new customer | Picks a subscription number and address block, and prints a Terraform module call |
| Failover drill | Shows each step with elapsed time |
| Eval | Runs the rules on generated stamps with planted faults |

## Why it is built this way

- **Rules in code produce the findings.** There are 21 of them, and the model is asked only to write. Limit: the fleet is a description you supply, and Azure is not read.
- **Some checks look across customers.** Shared subscriptions, keys and data stores, and overlapping address blocks, are found. Limit: names are compared as text, so a key id with an extra slash counts as another key.
- **A new stamp is audited with the fleet before you see it.** It takes the first free /22 inside 10.20.0.0/16. Limit: nothing is deployed, and the Terraform is text.
- **A model figure of two or more digits is checked.** If its digits are not among the facts, the built text is shown. Limit: single digits and words are not checked, and a sign, comma or leading point is ignored.
- **The drill adds up step times.** Limit: the step times are inputs, and no failover happens.

![A failover drill that misses the recovery time target](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-customer-stamp-auditor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Fleet JSON] --> A
  A --> R[Audit rules]
  A --> O[New stamp]
  A --> D[Failover drill]
  A --> M[Model gateway over HTTP]
  M --> N[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic |
| Page | One static HTML file |
| AI | A chat completions service whose base address is `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/azure-customer-stamp-auditor
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn stamp_auditor.api:app --port 8032
```

Then open http://localhost:8032.

## Technical details

- **Per stamp rules:** pipeline sign-in, client secret age over 90 days, shared runner, approval and scan gates, some standing privileged roles, emergency access account, public data store, key ownership and purge protection, zone redundancy, recovery region, replication lag, listed plan length, test older than 180 days and log forwarding.
- **Eval:** 101 generated cases. Faults are planted for 13 of the 21 rules. It was written alongside the rules, so it guards against regressions and is not a benchmark.
- **Bad input:** text that is not valid JSON is reported in the page. Some bad fields are reported poorly or cause a server error.
- **Privacy:** no database. With a gateway set and the model box ticked, it is sent the finding or drill facts, which include the customer name, and the request's forwarded or client address as an id.
- **Tests:** they cover the planted findings, onboarding, drill figures, the number check and the eval.
- **Not included:** no Azure calls, and the control family names are not a compliance claim.
