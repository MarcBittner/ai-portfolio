# AI tool security intake desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-tool-security-intake-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams keep asking to use new AI tools, and someone has to read the fine print before anyone signs
in. This app reads a tool's data promises and the access it asks for, then says yes, yes with
conditions, ask for more, or no.

**Live demo: [ai-tool-security-intake-desk.demo.tanglement.ai](https://ai-tool-security-intake-desk.demo.tanglement.ai)**

All tools, vendors, people and policies are invented. Access changes are simulated.

![A review with its decision and the facts read](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-tool-security-intake-desk/docs/main.webp)

## Try it

1. Press **1 Clean tool: approve**. The decision is approve, and each fact shows the sentence number it came from.
2. Press **2 Contradiction and a planted instruction**. The training statements disagree, so the decision is needs info. A line written for the reviewing AI is ignored.
3. In a new tab, press **3 Conditions, plan, approval**, then **Propose Workspace change**. Pick the requester in the list and press **Approve and apply**: it is refused. Pick the security engineer and it is applied.
4. Press **4 Drift check** to add the full Drive scope by hand. The page flags it. Press **Revert to approved**.
5. Press **5 Reject**. The tool is rejected, and there is no change plan.

## What it does

| Part | What it does |
|---|---|
| Request | Sample requests, or your own pasted text and scopes |
| Decision | The decision, how sentences were picked and a plain note for the requester |
| What the code read | Five facts from the vendor text, with who chose each sentence |
| Policy findings and OAuth scopes | One result per rule, and a smaller scope where one is known |
| Workspace change plan | A proposed grant that needs a second person |
| Drift and audit | Live scopes against the approved ones, and a chained log |
| Eval | Fact and decision checks on labelled text, without a model |

## How the AI is kept honest

- **The decision is code.** A model only helps pick a sentence when several could state a fact, and writes the note. The limit: the reading rules are simple text patterns and can misread a sentence.
- **A pick has to be relevant.** A model pick counts only if code already found that sentence relevant to the fact, and code reads the value from it.
- **Contradictions stop approval.** When the training or retention sentences that code reads give different values, the decision is at best needs info. The limit: the other facts take one sentence.
- **Planted instructions are skipped.** A sentence matching a few patterns is left out before code or model reads facts from it. The limit: other wording gets through.
- **The note is checked lightly.** Some notes that miss the decision are replaced by a template. The limit: the check looks for one word fragment, so a wrong note can pass.

![The drift check and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-tool-security-intake-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Sentence reader]
  E --> P[Policy and scope table]
  P --> W[Change plan, approval, drift, log]
  E -.sentence picks.-> G[Model gateway]
  A -.note.-> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | Sample requests in code; desks held in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

The server listens on your own machine, on port 8072 unless `PORT` says otherwise. Without `LLM_GATEWAY_URL` code picks the sentences and a template writes the note.

## Technical details

- **Policy:** training, retention, audit report, single sign-on, subprocessors and requested scopes each get a result.
- **No sign-in:** the approver is a name chosen in a list, so the refusal shows the rule, not real identity.
- **Pasted text:** it is cut at 3000 characters and at most 8 scopes are read. A scope that is not in the table counts as unknown.
- **The eval:** it tests the code path only, not the model's picks.
- **Not included:** a real Google Workspace connection and saved data.
