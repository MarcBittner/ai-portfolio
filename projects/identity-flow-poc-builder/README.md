# Identity Flow Proof of Concept Builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://identity-flow-poc-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team trying out a new sign-in system must show a customer that their pilot would really work.
This app turns call notes and recorded pilot samples into a sign-in flow, a replay and a verdict.

**Live demo: [identity-flow-poc-builder.demo.tanglement.ai](https://identity-flow-poc-builder.demo.tanglement.ai)**

The three customers and their samples are invented, and no real identity service is called.

![The requirements and risks read from a customer's call notes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-flow-poc-builder/docs/main.webp)

## Try it

1. Press **1. Retailer: analyze the call notes**. You see requirements and risks, each risk with its source.
2. Press **2. Generate flow and validate**. Four recorded logins are replayed and nine checks give a verdict.
3. Press **3. Lender: why is it not ready?** A recorded token gave an agent a permission that user did not hold.
4. Press **4. Apply the fix and re-run**. That check passes and the plan becomes READY.
5. Press **5. Show the eval** to see the injected defects and the gates.

## What it does

| Part of the page | What it does |
|---|---|
| Analysis | Reads requirements from the notes and lists defects found in the samples, with evidence |
| Flow and replay | Builds the sign-in steps and replays the customer's recorded logins through them |
| Agent token exchange | Lets you pick a user and permissions and see what the agent is given |
| Validator and checklist | Gives READY or NOT READY and lists who has to do what |
| Eval | Injects six kinds of defect into three customers and reports what was found |

## How the AI is kept honest

- **The model does not set the verdict.** Requirement values come from text patterns or their defaults, and READY comes from nine checks in code. The limit: the patterns are written for notes worded like these three.
- **The model picks only a listed factor.** It may choose the second sign-in step from the allowed list, with a reason whose digits are compared with the token lifetime and user count. The limit: it can prefer a weaker allowed factor, and give a poor reason.
- **The agent gets the overlap.** Issued permissions must be requested, held by the user and offered by a tool, and sensitive ones need the second step. The limit: whether that step happened is taken from the caller.
- **Defects are found in recorded samples.** Six diagnoses list evidence from the samples. The limit: the diagnoses cover only those six problems, as far as the samples show them.

![The lender's plan before and after the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-flow-poc-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  N[Call notes] --> R[Requirements in code]
  S[Recorded samples] --> D[Diagnoses]
  R --> F[Flow and token rules]
  M[Model gateway, optional] --> F
  F --> V[Nine checks]
  D --> V
  S --> V
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Data | In memory, three customers written in the code |
| Screen | One HTML page with its own script, no framework |
| AI | An optional model behind a model gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn idflow.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the model gateway to use a model.

## Technical details

- **Model box:** when a gateway is configured the box that lets a model help starts ticked. When a model reply is used, the page shows which tier answered.
- **Privacy:** there is no sign-in and no real customer data. With the box ticked, the notes and the visitor's address go to the gateway.
- **Limits:** the SAML check covers audience, recipient, a signed flag and age, not XML signature validation.
- **Code:** `flow.py` holds the flow and token rules, `health.py` the diagnoses, `agent.py` the model steps and checks.
- **Eval:** the defects are made by this project's own code, so it tests detection, not how common they are.
- **Not included:** a real identity provider, user provisioning and a database.
