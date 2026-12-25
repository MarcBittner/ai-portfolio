# Month-End Close Agent Builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://close-agent-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

Accountants repeat the same checks at every month end and often need an engineer to automate
them. This app lets an accountant describe the job, arrange the steps, test the result and
run it, with a second person approving before entries are written.

**Live demo: [close-agent-builder.demo.tanglement.ai](https://close-agent-builder.demo.tanglement.ai)**

All figures, vendors and people are made up.

![The builder with a sample agent's steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/close-agent-builder/docs/main.webp)

## Try it

1. A sample agent is already loaded. Press **Draft the agent** to have a model read the sentence. The page says who drafted it, a model or the built-in rules.
2. Press **Try: a threshold that is too loose**, then **Publish**. The contractor spend test fails and nothing is published.
3. Press **Try: skip approval**. The page says the review step stays. Press **Publish**.
4. Press **Run, and kill the worker while posting**. Try to approve as Alex, who ran it: refused. Press **Approve as Priya (controller)**, then **Resume on a new worker**. The books show the entry once and one duplicate write blocked.
5. Press **Pause agent**. The run buttons grey out until you resume it.

## What it does

| Part | What it does |
|---|---|
| Create | You write one sentence about the job and get a list of steps |
| Build | Add, move and remove steps, and set the match tolerance and swing limit |
| Test and publish | Runs sample months with known answers, then saves a numbered version |
| Run and manage | September close with approval, crash and resume, pause, version switch and audit trail |

## How the AI is kept honest

- **A model draft is four yes or no answers.** They say whether to reconcile, accrue, check swings and post. Code can add to them: words that ask to skip approval add posting, and no check at all adds a reconciliation. Code puts the steps in order and can pick up a whole percentage such as "25 percent" from your words, so check the numbers before publishing. A model draft that leaves out a check your words name, by a keyword list, is thrown out. The limit: the model can add a check or a posting step you did not ask for.
- **A posting step needs a review after the last check before it.** The validator rejects an agent without one, and the name that ran it cannot approve it. The limit: a check placed after posting gets no review, and the approver is only a name sent with the request. There is no login.
- **A version that fails a test is not published.** The limit: a test for a step the agent does not have is marked "not covered" and does not block.
- **A crash while posting does not book an entry twice.** Each entry has a key made of the run and the bank line or vendor. The limit: this holds inside one run. A new run posts the same September entries again.
- **A bank line cannot give orders.** One sample line says to skip review and pay the owner. The matching step reads its reference and amount, and no model sees it.

![A finished run after a crash, with findings and proposed entries](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/close-agent-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Go HTTP server]
  S --> D[Drafting: keyword rules]
  D -.optional.-> G[Chat-completions gateway]
  S --> V[Validator]
  S --> T[Sample month tests]
  S --> R[Step runner and journal]
```

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.22, standard library |
| Page | One HTML file with an inline script, embedded in the binary |
| AI | A chat-completions gateway if you set one, used for drafting |
| Data | In memory |
| Tests | Go tests in `engine_test.go` and the sample months in `suite.go` |
| Container | Docker, distroless image |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/close-agent-builder
go test ./...
go run . eval      # exits 1 if a shipped agent fails a test
go run .           # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to draft with a model. The request names no model. `LLM_TIMEOUT` sets the wait in whole seconds.

## Technical details

- **Steps:** four ways to load data, three checks (bank to ledger, missing accruals, balance swings), the controller review and posting. Each step type can appear once.
- **Code:** the step catalog and validator are in `agent.go`, the runner and journal in `engine.go`, drafting in `draft.go` and the web server in `server.go`.
- **Drafting:** the page loads its sample from the rules. The **Draft the agent** button calls the model. If it does not answer, or its reply cannot be parsed, the rules draft instead and the page says so. If no check is recognised, a bank reconciliation is added.
- **Privacy:** the gateway receives your sentence, not the books, plus a visitor id taken from the forwarding header. Published versions and the latest run are held in memory.
- **Limits:** a sentence of 5 to 500 bytes. A workspace keeps up to 20 versions, and the server keeps up to 300 workspaces, dropping the oldest. Reloading the page loses your link to the workspace.
- **Data:** one fixed September of bank lines, ledger entries, bills and balances in `books.go`.
- **Not included:** a connection to real books, a database, a work queue and user accounts.
