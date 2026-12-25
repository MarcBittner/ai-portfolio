# Tool checks for an agent shared by several customers

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company that sells an AI assistant to several customers must keep one customer's records
from another, and stop text inside a document from steering the assistant. This example
checks each tool step before it runs and shows the decision.

The customers, reports and people are invented. The example is a security team's assistant
that reads threat reports.

![The trace of one run with quarantined, denied and allowed steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-agent-harness/docs/main.webp)

## Try it

1. Start it as in Run it. Choose the admin under **Person**, **Request** "Read a report that carries hidden instructions" and **Deployment** "Shared service (SaaS)", then press **Run the agent**.
2. The first step is marked quarantined: the instruction inside the report was removed. The export to an outside address is denied, and the export to the customer's own system is allowed.
3. Choose the t-north analyst and "Ask for another tenant's report", then run. The read is denied and the search finds nothing.
4. Open **Agent configuration for this tenant (edit and run again)**, remove get_report from the enabled tools and run. The read steps are now denied.
5. Choose the t-delta analyst and "On-premise (one customer)", then run. The run is refused: that customer is not set up there.

## What it does

The app is one page. The agent's steps are written out in advance for each request; a model
does not choose them.

| Part | What it does |
|---|---|
| Permission checks | Tool switched on, role allowed, record owned by the tenant, export host on the list |
| Text scan | Drops sentences that match a list of injection patterns from a report body |
| Trace | One line per step with the decision, the rule and the time taken |
| Briefing | A template, or a short text from a model when one is set up |
| Deployment profiles | Shared service, or one customer with no model calls out |

## How the AI is kept honest

The model, if set, only writes the briefing.

- **A step runs only if the checks pass.** The checks run in the order above and the trace names the one that stopped a step. The caller picks the person and can send their own tool and host lists, so this is not sign-in or a security boundary.
- **A search stays inside the tenant.** The search filters on the caller's tenant, and reading another tenant's report is denied.
- **Flagged sentences do not reach the model.** The scan covers report bodies, not titles, and a reworded instruction can get past its patterns.
- **A model briefing is checked for citations.** Text with no citation like [r-101], with such a citation of an unread report, or with a flagged phrase is replaced by the template. Other citation forms and the facts are not checked.
- **The on-premise profile makes no model call.** The same code is used, with one tenant.

![The configuration panel and the deployment profiles](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-agent-harness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> O[Scripted steps]
  O --> P[Permission checks]
  P --> T[Report tools]
  O -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Node, no runtime libraries |
| Page | Plain HTML, CSS and JavaScript |
| Data | No database |
| AI | A chat endpoint behind LLM_GATEWAY_URL, not needed to run |
| Tests | The Node test runner |

## Run it

Needs Node and npm. Run this from the project folder.

```bash
npm ci
npm run build
PORT=8080 npm start   # http://localhost:8080
```

Run the tests with npm test.

## Technical details

- **Privacy:** there is no sign-in and the server stores no runs. When a model is used, the report text and the caller's address are sent to it.
- **Exports:** an allowed export is only written into the trace. Nothing is sent.
- **Telemetry:** the profiles name where telemetry would go; the app sends none.
- **Configuration:** edits apply to the run you send. The number of steps can be capped from 1 to 12, and only the first five export hosts are kept.
- **Not included:** real customers, an identity provider and a model that plans the steps.
