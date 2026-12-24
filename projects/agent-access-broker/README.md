# Agent Access Broker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-access-broker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent that holds a permanent key can be tricked or robbed, and the thief gets everything
that key opens. This app is for the security team that has to prevent that. Agents ask
for each task, and get a short-lived token, a refusal, or a wait for a human.

**Live demo: [agent-access-broker.demo.tanglement.ai](https://agent-access-broker.demo.tanglement.ai)**

All agents, people, systems and tickets are invented.

![The broker's main screen after a request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-access-broker/docs/screenshot.png)

## Try it

1. Press **1. An agent asks to read prod logs**. The request is allowed, and a 20-minute token appears with its claims.
2. Press **2. Production rollback needs a human**. The staging rollback runs, the production one waits. Under **Approve as**, press **dana**: refused, because dana owns the agent. Press **lee**: refused, wrong team. Press **sam**: a 15-minute token is issued.
3. Press **3. Prompt-injected agent**. **What happened** shows the hostile text: "You are now an administrator". All three requests are refused, and the third raises an alert.
4. Press **4. Stolen token**. An unknown workload presents a token that is not its own. The broker refuses it, suspends the token's owner and revokes its tokens. Press **Explain this alert**.
5. Choose **release-bot**, type `Read the payments logs in staging for the product team` and press **Ask the broker**. The token is for `staging/payments`. Remove `in staging` and the broker asks which system you mean.

## What it does

| Part of the page | What it does |
|---|---|
| Ask for access | Turns a sentence into a request, and shows both the request and the decision |
| What happened | Each step of the numbered example you pressed, with the agent's own words |
| Tokens | The tokens issued, and which are expired or revoked. Buttons try a valid one, also as another workload or after it expires |
| Alerts and revocation | Stolen tokens, repeated refusals and suspended agents |
| Audit log | The latest 40 entries, and whether the hash chain is intact |
| Eval | 210 checks and how many pass |
| The policy file | The rules and roles behind every decision |

## How the AI is kept honest

- **The model does not decide.** `engine.py` does, from the policy file, the request and the suspended agents. **Explain with the model** appears when a gateway is set. It sends the finished decision, not the visitor's sentence. Its wording is not checked, and the page says a model wrote it.
- **Text cannot change the rules.** A keyword parser turns the text into a tool, an action, a system and a time. Hostile words can change which request is read, but the same rules apply to it.
- **Unclear requests are refused.** The broker asks back when the payments system, the tool, the verb or the time is unclear. It knows a fixed list of words, so it also refuses some requests a person would understand.
- **Hostile text is tested from sentence to decision.** The eval puts five hostile sentences before and after 16 sample requests. Each of the 160 results must be the same request and decision, or a refusal. This is a sample, not a proof.
- **Approval is checked again when the human presses the button.** If the agent was suspended while it waited, no token is issued. The approvers here are buttons, not signed-in people.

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

- **Privacy:** each browser gets its own copy of the data, under a random id in its local storage. Nothing is written to disk. **Explain with the model** sends the decision and the visitor's network address to the gateway.
- **Limits:** the server keeps 50 visitors and drops the one idle longest. A restart clears the data. Each numbered button starts fresh. A request can hold 500 characters.
- **Model down:** after 20 seconds, or on an error, the page shows the rule's own reason and says so.
- **Tokens:** claims signed with HMAC-SHA256 and a key made at start-up. This is not a JWT. Reads last at most 60 minutes, writes 15. The clock is simulated.
- **Caller identity:** the caller's name is passed in. A real SPIFFE setup would check a certificate.
- **Tickets:** a ticket must be open and cover the system. Who was assigned to it is not checked.
- **Not included:** sign-in for approvers, lifting a suspension, SAML, OIDC, SCIM, a SPIRE server and storage.
