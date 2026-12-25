# Storefront reliability lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://storefront-graphql-slo-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

A shop's website depends on services for orders, stock, returns and more, and any of them
can fail. This small storefront lets you break one and watch what customers lose and when
the team gets paged.

**Live demo: [storefront-graphql-slo-lab-demo.tanglement.ai](https://storefront-graphql-slo-lab-demo.tanglement.ai)**

The orders, products and accounts are invented, and the services are simulated.

![The returns desk with an order and its lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storefront-graphql-slo-lab/docs/main.webp)

## Try it

1. On **1 Returns desk**, press **Return** beside a line. A return ticket appears, with the query and reply under it.
2. On **2 List builder**, describe a project and press **Build my list**. A list appears, labelled with who made it: a model or keyword rules. The model can take a while.
3. On **4 Reliability**, press **Send 30 requests**, then **Experiment: orders down**. The requests fail, the breaker opens and an alert fires.
4. Press **Experiment: stock down**. The returns desk keeps answering, with stock unknown.
5. On **5 Rollouts**, move the genai_list_builder slider and see which customers are on.

## Screens

| Screen | What it does |
|---|---|
| Returns desk | Start a return, or change a quantity before shipping |
| List builder | Turns a project description into a shopping list |
| Pro dashboard | Credit, quotes and recent orders for a trade account |
| Reliability | Error budget, breakers, alerts, logs and fault experiments |
| Rollouts | Percentage and kill switch for each feature |

## How the AI is kept honest

- **List items come from the catalog.** A model item with an unknown product code is dropped and a numeric quantity is held between 1 and 50. The list can still be a poor fit for the job.
- **Rules back up the model.** When the gateway cannot be reached or answers with an error status, or the reply has no usable item, keyword rules take over and the label says so. A description matching no keyword gets no list, and some broken replies fail the request.
- **Changes are refused when their check is down.** A return needs the returns policy service and a quantity change needs inventory. If it does not answer, nothing is applied.
- **Failure is bounded.** A service call that takes over 400 ms counts as a timeout. After 5 failures in a row the breaker skips the next 8 calls.

![The reliability tab after the orders service fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storefront-graphql-slo-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[Flask app]
  F --> Q[GraphQL schema]
  Q --> U[Six simulated services]
  F --> M[SLO monitor]
  Q --> L[List builder]
  L -.-> G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, Flask and graphql-core, served by Gunicorn |
| Page | JavaScript with no build step |
| Model | A gateway named by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/storefront-graphql-slo-lab
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src flask --app "storefront_gql.app:create_app()" run --port 8080
```

## Technical details

- **Critical services:** orders, catalog and lists fail a request that needs them. Returns policy, inventory and pro accounts leave a field empty on reads.
- **Objective:** 99% of requests succeed within 500 ms. A page fires at a burn rate of 14.4 over the last 20 requests, a ticket when the rate passes 3 over a window of at least 50.
- **Customer mistakes:** a request refused only as a bad request is left out of the budget.
- **Rollouts:** a customer's bucket is a hash of flag and name, so raising a percentage adds customers and keeps those already in.
- **Privacy:** without `LLM_GATEWAY_URL` set, a built-in public gateway address is used. The project description, up to 400 characters, and the user name are sent.
- **State:** held in memory and shared by all visitors. **Reset** restores the sample data and clears the reliability figures.
