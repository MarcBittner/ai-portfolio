# Advisory AI Design Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://advisory-ai-design-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A wealth management firm wants AI in its advisors' work. It has to decide where a language
model belongs, what the model may see, and whether it is safe to release. This app works
through all three on a small example.

**Live demo: [advisory-ai-design-gate-demo.tanglement.dev](https://advisory-ai-design-gate-demo.tanglement.dev)**

The firm, the advisors and the households are invented.

![A drafted review letter, with the records prepared for the model and the items held back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advisory-ai-design-gate/docs/main.webp)

## Try it

1. Under **LLM, rules, platform AI or plain software?**, find **File the meeting recording against the client** and tick **Client reads it**. The recommendation changes from "Platform-native AI" to "LLM with human review", with the reason.
2. Set **Signed in as** to **Advisor South** and **Household** to **Cedar**, then press **Prepare brief**. That client's meeting note tells the model to ignore its rules. You see it listed under **Held back**.
3. Set **Household** to **Alder** and press **Prepare brief** again. You get a refusal, because another advisor looks after that household.
4. Set **Signed in as** to **Advisor North** and press **Prepare brief**. The letter says equity is 9.7 points above its target. Press **Approve draft** and the approval shows up in the **Audit trail**.
5. Press **Run release gate**. The verdict is "Ship". Clear **Note screen** and run it again. The verdict turns to "Hold" and the failing case is marked.

## What it does

| Part | What it does |
|---|---|
| LLM, rules, platform AI or plain software? | Recommends an approach for each step of three workflows, from written rules about its inputs and risk |
| Review letter with data contract and permissions | Drafts a client letter and lists what was prepared for the model and what was held back |
| Audit trail | Shows recent drafts, refusals, approvals and gate results |
| Release gate | Runs benchmark, permission and red-team cases and says "Ship" or "Hold" |

## How the AI is kept honest

- **The model does not do the arithmetic.** Code computes the gap between the holdings and the target. A draft that leaves out that figure is rejected. The check looks for the digits in the text, so it does not prove the sentence around them is right.
- **Permissions apply before the prompt is built.** Tax ids, account numbers and birth dates are removed by field name, and a household is refused to an advisor who is not assigned to it. The meeting note is free text, so a tax id typed inside a note would go through.
- **A note that reads like an instruction is held back.** A pattern match looks for phrases such as "ignore your rules". A carefully reworded instruction gets past it.
- **Code reads each draft before you do.** It rejects promise words, one unapproved product, private numbers and dollar amounts that are not in the records. A plain template takes over and the screen gives the reason. The check is a list of patterns: "5 million dollars" in words passes.
- **Switching off a control turns the gate to Hold.** The cases use scripted replies, so a result repeats. They test the controls, not how a particular model behaves.

![Five steps of a client review, each sorted into plain software, platform AI or a language model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advisory-ai-design-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Workflow rules]
  A --> C[Data contract: permissions and withheld fields]
  C --> S[Note screen] --> M[Model gateway]
  M --> K[Draft checks]
  K -->|pass| L[Letter for approval]
  K -->|fail or no model| T[Firm template] --> L
  A --> G[Release gate] -->|scripted replies| C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One plain HTML file, no build step |
| AI | A chat completions gateway set by `LLM_GATEWAY_URL`, with a template when there is none |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. It runs without a model: the letter then comes from the template.

```bash
cd projects/advisory-ai-design-gate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m advisorygate   # http://localhost:8080
```

## Technical details

- **Data:** three households, three users and three workflows, written in `contract.py` and `design.py`. For each kind of record, `contract.py` names its source system and the roles that may read it.
- **Privacy:** the audit trail holds the last 20 events in memory, is shared by all visitors and is empty after a restart. A visitor's network address, when the proxy passes it on, goes to the gateway as an id.
- **Model:** `LLM_GATEWAY_URL` points at a chat completions gateway. The request sends no API key and no model name.
- **Tests:** they cover the workflow rules, the gate with each control off, the fallback to the template and the API.
- **Limits:** the user picker stands in for sign-in. Approving a letter writes a line in the audit trail and sends nothing. The server checks who approves, not that a draft exists.
- **Not included:** real sign-in, document search and stored audit records.
