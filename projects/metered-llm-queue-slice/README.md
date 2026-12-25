# AI answers through a queue, checked and priced

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://metered-llm-queue-slice.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A parent asks a family learning app for help, and each answer costs money. This app shows one
such request from start to end: filtered, queued, answered from a small activity library,
checked for a citation and priced.

**Live demo: [metered-llm-queue-slice.demo.tanglement.ai](https://metered-llm-queue-slice.demo.tanglement.ai)**

The app, its activities and its users are invented.

![A grounded answer with its trace, token count and cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/metered-llm-queue-slice/docs/main.webp)

## Try it

1. Press **Grounded answer**. The reply cites an activity such as [A1]. Below it are each step, the token counts and the cost.
2. Press **Prompt injection**. The input filter stops it, and the cost is zero.
3. Press **Needs approval**. A reminder is proposed. Press **Approve** or **Decline**. Nothing is really scheduled.
4. Press **Primary model down**, then **Worker crash**. The first moves to a second route. The second ends in a dead-letter queue after three tries.
5. Press **Run gate**, then **Run with two filter rules removed** and watch the gate fail.

## What it does

| Part | What it does |
|---|---|
| Try a request | Six sample buttons, a text box and **Run**, with a step-by-step trace |
| Your meter today | Requests, completed, blocked, cost against a daily limit, cost per completed task, a monthly estimate for 10,000 users and dead letters |
| Eval regression gate | Five checks on the filter, the activity search and the citation rule |
| The AWS side | Buttons that show an architecture assessment and a Terraform module |

## Why it is built this way

- **A question the filter blocks is not queued.** The filter runs when the request is admitted and returns before queueing. Limit: it is six patterns and a length check, so a reworded attack can pass.
- **A reply must cite a retrieved activity, or it is discarded.** The reply needs at least one id like [A1], and each id of that form must be one that was retrieved. The second route is tried next, and a fixed template answers if no reply passes. A discarded reply is still priced. Limit: the text is not compared with the activity.
- **The reminder waits for a person.** Code, not the model, proposes it when an answered question, after masking, contains "remind". Limit: other wordings, and questions with no matching activity, get no proposal.
- **A crashing job is not retried for ever.** After three receives it moves to a dead-letter list. Limit: the queue is in memory, so a restart empties it.
- **The gate calls no model.** It can run on each change. Limit: its few cases are written by hand beside the rules, so a pass says little about other attacks.

![The gate failing after two filter rules are removed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/metered-llm-queue-slice/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI: filter and admit]
  A --> Q[(In-memory queue)]
  Q --> W[Three worker threads]
  W --> R[Keyword search over six activities]
  W --> G[Model gateway, optional]
  W --> C[Citation check and price]
```

The repository also holds an AWS version of the path: API Gateway, Lambda, SQS with a dead-letter
queue, DynamoDB and Bedrock. It is covered by tests with fake clients and has not been applied to an
AWS account.

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page with its own script |
| Model | A chat-completions gateway, set with `LLM_GATEWAY_URL` |
| Cloud design | Terraform and Lambda handlers for AWS |
| Tests | pytest and the eval gate |

## Run it

Needs Python 3.11 or later with `venv`.

```bash
./run.sh setup
./run.sh test
./run.sh eval
# export LLM_GATEWAY_URL=http://your-gateway   (optional)
./run.sh serve               # http://127.0.0.1:8032
```

Without a gateway, a question that matches an activity is answered from the fixed template.

## Technical details

- **Model routing:** two routes, small and large. A question over 220 characters after masking, or with more than one question mark, starts on the large one. A gateway that returns an error or cannot be reached is tried twice per route, and a 429 reply moves on at once. A reply of an unexpected shape can fail the job.
- **Prices:** an illustrative table held in the code. Costs are token counts times that table, not a bill. In the live demo both routes go to one gateway, and the page shows which tier answered.
- **Daily limit:** a new request is refused once 40 requests or $0.02 are recorded for that user id today. Cost is recorded after each reply, so quick requests can pass that amount. There is no sign-in, and the id comes from the browser, so this is not a security control.
- **Privacy:** before a question is stored, a few patterns mask common forms of email addresses, US phone numbers and social security numbers. They miss other forms, sometimes leaving part of an address, and card numbers are not masked.
- **AWS path:** it has no daily limit per user, at most one model call per delivery and no route to read a result. [docs/ASSESSMENT.md](docs/ASSESSMENT.md) lists the gaps and a phased plan.
- **Data:** state is in memory and is lost on restart.
