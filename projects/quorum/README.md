# Contract review with a team of AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quorum.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone has to read a contract for the clauses that could hurt. This app splits that work
among small AI agents, lists the risky clauses, masks some personal data before any model sees
it, and keeps a record of each step.

**Live demo: [quorum.demo.tanglement.ai](https://quorum.demo.tanglement.ai)**

The sample contracts and policy texts are invented.

![A contract review with its agent pipeline and flagged clauses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quorum/docs/main.webp)

## Try it

1. Press **Review the MSA**. The risk report lists the flagged clauses with severity. This button uses the offline rules, so no model is called.
2. Read **Per-step trace** and **Tamper-evident audit chain**. You see the steps with tier, time and cost, counts of masked items and the entry hashes.
3. Press **Review the health-data DPA** to run a second contract.
4. Press **Ask a policy question**. A second workflow runs on the same engine and reports whether its citations hold.
5. Paste your own text with lines like "Clause 1: ..." and press **Review contract**.

## What it does

| Part | What it does |
|---|---|
| Run a governed workflow | Pick a sample or paste a contract, and a routing mode |
| Agent pipeline | A clause extractor, then five risk scorers, then a redline drafter |
| Risk report | Flagged clauses with class, severity and reason |
| Exec summary & redlines | A short summary and suggested changes for findings |
| Per-step trace | Provider, model, cost and the start of the masked prompt |
| Audit log | An entry per step with a hash, and the verify result |
| Replicable pattern | The policy-qa workflow: retrieve, answer, check citations |

## How the AI is kept honest

- **Some personal data is masked before a prompt reaches a model.** Patterns cover email addresses and common forms of US social security, phone and account numbers. Many forms get through, including social security and card numbers written with spaces, names and street addresses.
- **The risk tally is worked out by code.** It counts findings, keeping one per clause number and class. The executive summary is written separately and can give another count.
- **A model call that errors moves on to the next provider, then to built-in rules.** A reply of the wrong shape can end the run with an error, and text that is not JSON can give a report with no risks.
- **Audit entries carry hashes, and a run checks them when it ends.** On a long contract the parallel steps can break the chain, so a run can read as not verified. The log lives in memory.

![The audit log after a run, with masked-item counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quorum/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> O[Orchestrator] --> R[Mask personal data]
  R --> M[Model providers or offline rules]
  O --> L[(Audit chain in memory)]
  A --> T[Risk tally]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Storage | runs in memory, page settings in the browser |
| AI | Anthropic, OpenAI, Ollama, OpenRouter or a shared gateway, whichever is set, with offline rules last |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder. No keys are needed.

```bash
./run.sh setup
./run.sh demo
./run.sh test
./run.sh serve
```

The server listens at `127.0.0.1` on port 8021 by default.

## Technical details

- **Routing:** `LLM_MODE` sets the server's default. In the auto and local modes, a page that finds Ollama on your own machine sends it the masked prompts.
- **What the record holds:** the audit chain keeps a shortened copy of each step's masked prompt and output. The stored trace keeps the whole output.
- **Trusting completions:** a direct API caller can submit its own text as a step's model reply; it is recorded as an Ollama reply.
- **Retention:** the last 50 runs can be read back by run id. A restart clears them.
- **Data:** three sample contracts with planted risky clauses and a small policy list. With no model set up, `./run.sh eval` scores the offline rules against the contracts, which shows the rules match this data and no more.
- **Known gap:** the policy-qa panel can show a dash instead of the answer text. The answer is in the trace returned by `/run`.
- **Not included:** sign-in, saved history, file upload and legal advice.
