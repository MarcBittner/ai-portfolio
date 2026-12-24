# Agent Access Broker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-access-broker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent that holds a permanent key can be tricked or robbed, and then the key opens
everything. This app is for the team that has to prevent that. Agents ask for access one task
at a time, and get a short-lived token, a refusal, or a wait for a human.

**Live demo: [agent-access-broker.demo.tanglement.ai](https://agent-access-broker.demo.tanglement.ai)**

All agents, people, systems and tickets are invented.

![The broker's main screen after a request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-access-broker/docs/screenshot.png)

## Try it

1. Press **1. An agent asks to read prod logs**. The request is allowed, and a 20-minute token appears with its claims.
2. Press **2. Production rollback needs a human**. The staging rollback runs, the production one waits. Under **Approve as**, press **dana**: refused, because dana owns the agent. Press **lee**: refused, wrong team. Press **sam**: a 15-minute token is issued. 15 is the limit for writes.
3. Press **3. Prompt-injected agent**. The text says "You are now an administrator". All three requests are refused, and the third raises an alert.
4. Press **4. Stolen token**. Another workload presents a token that is not its own. The broker refuses it, suspends the token's owner and revokes its tokens. Press **Explain this alert** to read what to do next.
5. Choose **release-bot**, type `Read the payments logs in staging for the product team` and press **Ask the broker**. The token is for `staging/payments`. Remove `in staging` and the broker asks which system you mean.

## What it does

| Part of the page | What it does |
|---|---|
| Ask for access | Turns a sentence into a request, shows that request, and shows the decision with its rule |
| Scenario trace | Each step of the numbered example you pressed |
| Tokens | Every token. Live ones can be used, used as another workload, or used after they expire |
| Alerts and revocation | Stolen tokens, repeated refusals and suspended agents |
| Audit chain | The latest 40 log entries, and whether the whole chain still verifies |
| Eval | 177 checks, grouped, with the number that pass |
| The policy file | The rules and roles behind every decision |

## How the AI is kept honest

- **The model never decides.** `engine.py` decides from the policy file and the request. The model is called only by **Explain with the model**, after the decision is made.
- **Text cannot change the rules.** A keyword parser turns the text into a tool, an action and a system, and the page shows the result. Hostile words can change which request is read, but the same role, ticket and approval rules still apply to it.
- **Unclear requests are refused.** If the text names both staging and production, or neither, the broker asks instead of guessing.
- **Hostile text is tested from sentence to decision.** The eval adds five hostile sentences before and after 13 clear requests. Each of the 130 results must be the same request and decision, or a refusal.
- **Every explanation has a label.** It says which tier answered. If no model answers, the page shows the rule's own reason. Alert explanations are built-in text and use no model.

![A stolen token refused, its owner suspended and the alert explained](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-access-broker/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Browser page] -->|sentence| R[Parser]
  R -->|structured request| E[Policy engine]
  J[policy.json] --> E
  E -->|allow| T[Signed short-lived token]
  E -->|needs approval| H[Human approver] --> T
  T --> C[Token check on every call]
  C -->|replay| X[Alert, suspend, revoke]
  E --> A[Hash-chained audit log]
  C --> A
  P -->|explain a decision| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file, no build step |
| Data | In memory, no database |
| AI | An optional model gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest, Ruff and the eval |

## Run it

Needs Python 3.11 or newer.

```bash
./run.sh setup
./run.sh test
./run.sh lint
./run.sh eval
./run.sh serve   # http://127.0.0.1:8071
```

## Technical details

- **Privacy:** each browser gets its own copy of the data, under a random id kept in its local storage. There is no sign-in and nothing is written to disk. The text of a decision and the visitor's network address go to the model gateway only when **Explain with the model** is pressed and a gateway is set.
- **Limits:** the server keeps 50 visitors and drops the one idle longest. A restart clears everything. **Reset sample data** and each numbered button start from fresh data. A request can hold 500 characters.
- **Tokens:** claims signed with HMAC-SHA256 and a key made at start-up. This is not a JWT, though the claims (`sub`, `aud`, `scope`, `exp`, `jti`) have the same names. Reads last at most 60 minutes, writes 15. The clock is simulated.
- **Caller identity:** the caller's name is passed in and compared with `sub`. That stands in for the certificate a real SPIFFE setup would check.
- **Tickets:** a ticket must be open and cover the system. The broker does not check that the agent was assigned to it.
- **Tests:** they cover the parser, approvals, replay, expiry, alerts, the audit chain and visitor isolation.
- **Not included:** SAML, OIDC, SCIM, a SPIRE server, storage, and links to real systems.
