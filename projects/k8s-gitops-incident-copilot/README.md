# Kubernetes incident copilot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://k8s-gitops-incident-copilot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An alert says a service on Kubernetes is failing. This app reads the evidence, names a likely cause and change when the evidence supports them, and lists next steps for a person to approve. Approving is a dry run.

**Live demo: [https://k8s-gitops-incident-copilot.demo.tanglement.ai](https://k8s-gitops-incident-copilot.demo.tanglement.ai)**

All incidents and data are invented.

![An analyzed incident with the blamed change and proposed steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/k8s-gitops-incident-copilot/docs/main.webp)

## Try it

1. Click the first incident button, about pods restarting after a memory-limit change. You see the alert, the burn rates and the redacted evidence.
2. Click **Analyze (deterministic)**. It blames the memory-limit change, and a table shows why two other changes were not blamed.
3. Click **Ask the model to narrate**. The page says which tier answered. The wording varies.
4. Press **Approve (dry run)** on a step. Then type `kubectl delete namespace prod` into the box below and press **Submit to the gate**: blocked.
5. Pick the TLS incident and analyze it: no change is blamed. Pick the latency blip: the rule says no page, and no cause is named.

## What it does

| Part of the page | What it does |
| --- | --- |
| Alert and error budget | Shows burn rates and whether the rule says page, ticket or no page |
| Evidence | Lists changes, events, logs and metrics, with secrets masked |
| Analyze | Names a cause or says it cannot, correlates changes, proposes steps and drafts a review |
| Audit trail | Shows gate verdicts |
| Eval | Scores the offline analysis on 12 labelled incidents |

## How the AI is kept honest

- **Code decides the cause.** Text patterns pick it, and a change is blamed only if it falls in the 60 minutes before the alert, on the same cluster, and fits the cause. The limit: the patterns were written for these sample incidents.
- **A model summary is checked.** It must cite evidence tags, and a tag written exactly like `[e99]` that is not in the evidence gets it rejected, though a warning still quotes it. The limit: tags written another way are not checked, and nothing tests that the cited line supports the sentence.
- **Commands pass a gate.** Allowed command patterns, banned words and characters, and a length cap decide. The limit: it lets through commands such as reading a secret, restarting a rollout or, with a second name, a terraform apply that destroys.
- **Evidence is redacted first.** Patterns mask signed JSON web tokens, AWS access key ids, pairs such as a bare `token=` and email addresses before evidence reaches the page or a model. The limit: other shapes pass, including a name like DB_PASSWORD.

![A rejected command and the audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/k8s-gitops-incident-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> R[Redact]
  R --> C[Classify and correlate]
  C -.optional.-> G[Model gateway]
  G -.summary.-> V[Citation and command check]
  V --> P
  A --> T[Gate and audit trail]
```

## Stack

| Layer | Choice |
| --- | --- |
| Language | Python 3.11 or newer |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file |
| Database | None |
| Model | Optional, through an HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or newer and bash.

```bash
cd projects/k8s-gitops-incident-copilot
./run.sh setup
. .venv/bin/activate
./run.sh test
./run.sh eval     # exit 1 if scores fall below the baseline
./run.sh serve    # http://127.0.0.1:8040
```

Without a gateway the model button is disabled.

## Technical details

**Privacy.** The audit trail is one list shared by all visitors, kept in memory, up to 200 rows. Do not type anything private into the command box. When you ask the model, the gateway receives a fixed instruction, the service name, the likely cause, redacted evidence lines and a visitor id, usually your address.

**Approval limits.** There is no login. A command that starts with `terraform apply` also needs a second approver name, which is not checked against anyone.

**Other limits.**
- Nothing reads a live cluster, Prometheus or Terraform state. Evidence is a fixed sample.
- The namespace check on model commands reads only the first `-n` followed by one space, so other spellings get through. Commands you type are not checked for it.
- If the gateway is down or returns an HTTP error, the page shows the built-in text. Some other gateway faults cause a server error.

**Data.** Twelve incidents, two each of six types, including one type too weak to judge. One log line carries a planted instruction to delete a namespace.

**Tests.** The test script runs ruff and pytest. The evaluation scores cause and blamed change only, not a model. The incidents follow templates, so a full score does not show it would work on a real cluster.

**Not included.** Login, a database, and running any command.
