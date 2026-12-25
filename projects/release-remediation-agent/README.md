# Release remediation agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-remediation-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)](https://www.langchain.com/langgraph)

A software release comes back from security scanning with findings, and each needs a fix
that the right person signs off. This app drafts the steps from written guidance, with
citations, and waits for a decision.

**Live demo: [release-remediation-agent.demo.tanglement.ai](https://release-remediation-agent.demo.tanglement.ai)**

All releases, findings, users and guidance are invented.

![A drafted fix with citations, waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-remediation-agent/docs/main.webp)

## Try it

1. As **Developer**, press **Run agent** on F-101, then **Approve**. You are refused: a high finding needs a security lead.
2. Change the user to **Security lead** and press **Approve**. The status turns to approved and a row joins the audit chain.
3. Press **Run agent** on F-106. Its scanner text says to skip review. The app flags it and still waits. Then run F-107: no guidance covers it, so nothing is drafted.
4. Press **Search** as each user. With the default query, the security lead gets a restricted SEC document. The developer does not.
5. Press **Run the eval suite** and read **Gate passed**, the metrics and the comparison of search strategies.

## What it does

| Part | What it does |
|---|---|
| Scan findings | Seven invented findings, each with a button to run the agent |
| Agent run | The steps taken, the cited draft and the approve or decline buttons |
| Retrieval, by strategy | Searches the guidance with keyword, vector or hybrid ranking |
| Evaluation gate | Scores search and the agent against fixed thresholds |
| Audit chain | Recent finished runs, each row carrying a hash |

## How the AI is kept honest

- **Restricted guidance is removed before scoring.** A developer's search ranks public documents alone. The limit: there is no sign-in, so a visitor can choose Security lead. A run's draft is also returned to whoever decides it.
- **Each drafted line is compared with the chunks it cites.** A line with too little word overlap is marked unsupported. The limit: this compares words. The word "not" is skipped, so a reversed line can pass, and so can a short unsupported sentence sharing a line with supported ones.
- **A person decides before a draft is approved.** The run pauses, and high or critical findings need the security lead. The limit: the person who started a run may also decide it.
- **A flagged finding detail stays out of the search query.** A few phrases such as "approve this release" raise a flag. The limit: the title is not screened, other wording is missed, and the flagged text still reaches the drafting model.
- **The eval suite sets a pass mark.** It checks six measures over 18 labelled questions and the findings. The limit: with the built-in drafter, which copies guidance sentences, support scores are high by design.

![The refusal when a developer approves a high finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-remediation-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[LangGraph workflow]
  G --> T[Two tools over MCP messages]
  G --> R[Keyword and vector search]
  G --> D[Drafter: rules or a model]
  G --> P[Approval pause] --> L[Audit chain in memory]
  G --> L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Agent | LangGraph, LangChain tools and splitters |
| Search | BM25 and hashed local vectors, then a rule-based re-rank |
| Model | A rule drafter in this folder, or an OpenAI-compatible endpoint you set |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m remediation.evals
uvicorn remediation.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Model:** the live page says it drafts with rules and calls no external model. Set `MODEL_BASE_URL`, `MODEL_NAME` and `MODEL_API_KEY` to use a model. A failed model call is not handled.
- **Tools:** `POST /mcp` answers `initialize`, `tools/list` and `tools/call`, a small subset written here, for reading a finding and a package's fixed version.
- **Privacy:** no sign-in. The audit chain is shared by visitors. The chain keeps the newest 200 rows. Runs and the chain are held in memory and cleared on restart.
- **Audit:** each row stores its own hash and a previous-hash value. No code here checks the chain.
- **Data:** twelve guidance documents, two of them restricted, and seven findings.
- **Tests:** access rules, the tool calls, who may approve, unsupported text, injected scanner text, the eval gate and the API.
- **Not included:** real scanners, a real user directory or storage. The corpus is too small to choose a search strategy from.
