# Restricted AI data science gateway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://restricted-ai-data-science-gateway-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Data science teams want help from AI, but some are not allowed to use it, and others may share
only part of their data. This app is one gateway that applies the rule of each team's
workspace, shows the text that would be sent to a model, checks it for private values and
keeps a log.

**Live demo: [restricted-ai-data-science-gateway-demo.tanglement.dev](https://restricted-ai-data-science-gateway-demo.tanglement.dev)**

All datasets, people and patient numbers are invented.

![The text that would be sent for one workspace and the drafted code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restricted-ai-data-science-gateway/docs/main.webp)

## Try it

1. "Clinical research" is selected and its **Policy** reads AI off. Press **Ask**: the request is refused, and the audit log records 0 bytes.
2. Press "Operations analytics", then **Ask**. The panel headed "What left this workspace" holds column names and types, no values. Choose **Python** and ask again.
3. Press "Growth experiments", then **Ask**. Sample rows appear, with patient names and ids shown as `<masked>`.
4. Set **Policy** to **AI off** and press **Ask**: this workspace is refused too. Set it back to **Masked sample**.

## What it does

One page with these parts.

| Part | What it shows |
|---|---|
| Workspace cards | Three invented teams, each with its current rule |
| Ask the assistant | A dataset, a language, the rule and your request |
| The result | The outgoing text with its size and a short hash, the masked columns, the check and the drafted code |
| Audit log | The recent requests, allowed or refused, with their size and check result |

The three rules are AI off, Schema only (column names and types) and Masked sample (the same
with three sample rows whose private columns are hidden).

## How the AI is kept honest

- **A workspace with AI off builds no prompt.** The rule is decided before any text is put together. Limit: there is no sign-in, so a visitor can change the rule.
- **You see the text built for the model.** A request that passes the check shows it with its size. Limit: with no model set up, a script drafts the code and nothing is sent, although the panel still says what left.
- **The text is checked for private values before it goes.** It is searched for each value of the columns marked private in the chosen dataset. Limit: a name typed in another case, part of an id, or a value from the other dataset gets through.
- **The drafter is named.** The result says live model or scripted stand-in. Limit: the script ignores your request and writes the same kind of summary for the dataset.

![A refused request and its line in the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restricted-ai-data-science-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> P[policy of the workspace]
  P -->|allowed| C[build text and mask]
  C --> L[leak check]
  L --> M[model or script]
  S --> A[(audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library only, with the page built into the binary |
| Screen | One HTML page with its own script |
| Model | A chat completion endpoint when set, and a built-in script |
| Tests | Go tests for refusal, masking, the check, rule changes and an evaluation |

## Run it

Needs Go 1.22 or newer. Run from this folder. No model is needed.

```bash
go test ./...
go run ./cmd/gateway eval
go run ./cmd/gateway   # http://localhost:8080
```

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to add one. The app calls `/v1/chat/completions` there and sends no model name and no key, so the gateway has to choose the model. It receives your request and the text shown on the page.
- **Private columns:** they are marked by hand in the sample data. Nothing finds them for you.
- **State:** rules and the log are held in memory, shared by visitors and lost on restart. The log keeps the last 200 entries.
- **Sample:** only the first three rows are sampled.
- **API:** `GET /api/workspaces`, `PUT /api/workspaces/{id}/mode`, `POST /api/assist`, `GET /api/audit` and `GET /health`.
- **Not included:** sign-in, finding private data, and running the drafted code.
