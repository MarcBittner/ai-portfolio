# Legacy code evidence orchestrator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legacy-code-evidence-orchestrator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Someone asked to change an old insurance claims system first has to find where a rule lives and
what else depends on it. This app answers such questions about a small sample system, and shows
the file and line behind each claim it makes.

**Live demo: [legacy-code-evidence-orchestrator.demo.tanglement.ai](https://legacy-code-evidence-orchestrator.demo.tanglement.ai)**

The claims system and its data are invented: 11 source files.

![An answer about a claims rule with its verified claims and source lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-code-evidence-orchestrator/docs/main.webp)

## Try it

1. Press **Out-of-network penalty & prior auth**. Read the answer, then the claims with their file and line.
2. Press **Impact: deductible reset at policy year boundary**. Type a name in the approver box and press **Approve change plan**.
3. Press **Procedure 99213: covered and fee**. The answer gives values from the rule and fee tables.
4. Press **Unsupported question (refusal)**. The app declines to answer.
5. Press **Run eval with stale index (simulate regression)**. The regression gate fails.

## What it does

| Part | What it does |
|---|---|
| Guided questions | Five sample questions, and a box for your own |
| Answer | The text, whether it is grounded, and who phrased it |
| Verified claims | Each claim with the cited line of code |
| Agent trace | The steps taken and the tool calls |
| Human approval gate | Approve or reject a drafted change plan |
| Offline eval and regression gate | Scores on set questions, and a degraded run |

## How the AI is kept honest

Code finds the evidence and builds the claims. A model, if one is set, only rephrases them.

- **A claim is kept only when its cited line matches.** The line must exist and contain one of the claim's anchor words. Limit: that does not prove the claim follows from the line.
- **Digits in a rephrasing are compared with the claims.** A reply such as "71 percent", when no claim holds 71, is replaced by the template answer. Limit: the check is simple, so wrong words and other ways of writing a number can pass.
- **With no surviving claim, the app declines.** Limit: a question sharing words with the code can get unrelated claims. "What is the dental member discount?" is answered with lines about member ids.
- **A change plan waits for a named person.** The page holds it as a draft until someone approves or rejects it, and each decision goes into a chain of SHA-256 hashes. Limit: the name is free text, nothing is executed, the chain is in memory, and a direct request with any decision other than reject counts as approval.
- **Shifted line numbers fail the gate.** The degraded run shifts indexed line numbers by three, and the gate fails. Limit: the eval has six questions written for this code.

![A drafted change plan approved by a named person, with its audit entries](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-code-evidence-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> P[Planner]
  P --> R[Retrieval]
  R --> T[Tracer and code tools]
  P --> T
  T --> V[Verifier]
  V -.optional.-> M[Model rephrases]
  M --> A
  V --> A[Answer or change plan]
  A --> H[Approval by a person]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node, its HTTP server and one static page |
| Data | 11 invented source files held in code |
| AI | A chat completions service, if one is set |
| Tests | Node's test runner and an offline eval |

## Run it

Needs npm and Node; the tests here ran on Node 24, and the container uses Node 22.

```bash
npm install
npm test
npm run eval
npm run typecheck
npm start            # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to a chat completions service that needs no model name or key to have answers rephrased.

## Technical details

- **Workflows:** retrieve and answer, impact analysis with approval, and table lookup.
- **Tables:** table lookups are shown from the template and not sent to a model.
- **Eval:** floors are 1.0 for groundedness, traceability and refusal, 0.85 for evidence recall and 0.6 for citation precision.
- **Limits:** a question can be up to 500 characters, and the server keeps the last 100 runs. Impact analysis follows the sample code's structure and is not a general static analyzer.
- **API:** `GET /health`, `GET /api/meta`, `GET /api/patterns`, `GET /api/eval`, `POST /api/ask` and `POST /api/approve`.
