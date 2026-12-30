# An agent inside a client's business systems, with every call checked

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-system-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-AWS-844FBA?logo=terraform&logoColor=white)](infra/)

A client wants an agent to answer customer mail and act in its CRM, billing and visit calendar.
The risk is a confident wrong action: another customer's record, a credit nobody owes, a reply
that says something happened when it did not. This app puts code between the agent and those
systems. All firms, people and records in it are made up.

## What you can do

- Run a customer mail through fixed rules, a free language model, or a recorded weak agent.
- See each proposed tool call: ran, waiting for you, or refused, with the reason.
- Approve or reject each change and watch the records move.
- Compare the weak agent's mail runs with the checks on and off.

## The rules in code (`src/agentdesk/checks.py`)

| Rule | What it stops |
| --- | --- |
| The account comes from the sender's address, never from the model | Reading or changing another customer |
| Only listed tools, with exact argument names and types | Invented tools and malformed calls |
| Credits stay within the open amount and a $500 limit | Over-crediting and large credits |
| A new date must be in the mail, in the future, with a crew free | Invented or impossible bookings |
| A reply may not claim an action, or state a dollar amount, date, record id or phone number that no record holds | Made-up statements to the customer |
| Every change and reply waits for a person, and is checked again on approval | Unreviewed writes |

The model is shown only the sender's own records. The reply check matches phrases and figures;
a person still reads each reply before it goes.

## Run it

```
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8049
./run.sh test
```

`LLM_GATEWAY_URL` points at any OpenAI-compatible chat endpoint; without it the rules propose the calls.

## AWS

`infra/` holds Terraform for the service on ECS Fargate behind a load balancer:

```
cd infra && terraform init && terraform apply -var image=<registry>/client-system-agent-desk:<tag> -var certificate_arn=<arn>
```

Runs are kept in memory, so the service is set to one task.
