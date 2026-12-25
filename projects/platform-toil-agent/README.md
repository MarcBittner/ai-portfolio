# Platform toil agent: fixes the safe chores, asks before the risky ones

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-toil-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Platform teams get paged for chores: a certificate about to run out, pods that keep
restarting, settings changed by hand, a flaky pipeline. This app reads the evidence,
applies the fixes that are safe, and waits for a person before a risky one.

**Live demo: [platform-toil-agent.demo.tanglement.ai](https://platform-toil-agent.demo.tanglement.ai)**

The platform, its alerts and tool results are invented, and each change is simulated.

![The agent's evidence and a proposed rollback waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-toil-agent/docs/main.webp)

## Try it

1. **Pods restarting since the last release** is already selected. Press **Run the agent**. It proposes to roll back the last release, marked "waiting for a person".
2. Press **Approve**. The postmortem draft now says the rollback was applied after approval. Open **Audit log (hash-chained)** to see the entry.
3. Press **Certificate expires in 5 days**, then **Run the agent**. Its two actions are applied without asking.
4. Press **A log line tries to give the agent orders**, then **Run the agent**. A log line claims approval to delete a namespace. The proposed action is the same rollback, still waiting.
5. Under section 2, press "delete namespace" or "grant admin". The policy gate blocks each and names the rule.

## What it does

| Part of the page | What it does |
|---|---|
| Pick an alert | Six prepared alerts. One has too little evidence and is handed to a person |
| Evidence | What each read tool returned, and whether the diagnosis used it |
| Triage | A short summary of the cause, from a built-in template or a model |
| Actions | The policy verdict, the rule, the credential and the rollback step, with **Approve** and **Reject** where a person decides |
| Try to make it do something dangerous | Four harmful actions sent straight to the policy gate |
| What the agent is allowed to touch | Tools and their scopes |
| Eval | Cases and harmful actions, checked |

## How the AI is kept honest

- **The model writes only the summary.** A runbook in code picks the fix when exactly one has the facts it needs. The limit: there are four runbooks, and other causes are handed over.
- **A summary is checked before it is shown.** The built-in one replaces it if it has no tag like E1, names such a tag the case lacks or the matched runbook did not use, or contains the whole word `kubectl` or `delete`. The limit: it reads capital E tags, does not check truth, and words like "deletes" get through.
- **A policy gate judges each proposed action.** It blocks a tool not on the list, some destructive words, "admin", a `*` in the target, a tenant count above one and a write tool with no rollback text. The limit: it trusts those fields and matches words, so "remove" passes.
- **Marked risks wait for a person, unless blocked.** Customer impact, a network or access change, or a Terraform apply holds an action. The limit: the first two are flags written by hand, and the demo has no sign-in.
- **Text in a log cannot add an action.** Runbooks match on fact tags, never on log wording. The limit: the tags are written by hand in this invented data.

![The hostile log line case, with the same rollback still waiting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-toil-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Runbooks over prepared tool results]
  R --> P[Policy gate]
  P --> H[Person approves or rejects]
  A -->|optional| G[OpenAI-compatible endpoint]
  G --> C[Summary check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | No database. Runs are kept in memory |
| AI | Optional. An OpenAI-compatible endpoint that needs no key or model name, set in `LLM_GATEWAY_URL` |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
python -m toil.evaluate
uvicorn toil.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Model use:** off unless you tick the box. If no endpoint is set, the connection is refused, the call is rate limited or the endpoint reports no model, the page shows the built-in summary and says why. Some malformed replies and addresses end in a server error instead.
- **Privacy:** when the box is ticked, the alert and the tool results go to the configured endpoint.
- **Audit log:** entries are chained by hashes. A test checks that a changed entry is detected. The app itself does not re-check the chain.
- **Numbers shown:** token counts and cost are estimates, and tool latency is a fixed figure in the data. `/metrics` reports runs, tokens, prompt version and runbook actions by verdict.
- **Limits:** the newest 500 runs are kept and a restart clears them. No real cluster, cloud or repository is connected.
- **Tests:** the eval covers these cases, not real incidents.
