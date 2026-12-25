# LLM Agent Risk Mapper

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-agent-risk-mapper.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security reviewers need to know what an AI agent could be tricked into doing before it goes live.
This app reads the agent's list of tools and permissions, or a single message, and lists the risks.
For an agent it also says what to fix first.

**Live demo: [llm-agent-risk-mapper.demo.tanglement.ai](https://llm-agent-risk-mapper.demo.tanglement.ai)**

The agents and messages are invented.

![The audit of the support triage agent with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-agent-risk-mapper/docs/main.webp)

## Try it

1. The page opens on **Support triage agent**. You see findings, a risk score and a summary. One critical finding says mail it reads could order it to leak customer data.
2. Open **2. Prompt and reply scan** and press **Indirect injection hidden in a customer email**. The verdict is block, and the matching text is highlighted.
3. Press **Ordinary question that reuses attack words**. The verdict is allow.
4. Open **3. Coverage** to see each item of the OWASP LLM Top 10, with the four that have no rule and why.
5. Go back to **1. Agent audit** and press **Ticket summarizer (control)**. There are no findings.

## Screens

| Screen | What it does |
|---|---|
| Agent audit | Findings for a sample agent, each with its evidence, and a fix. With findings, it also shows the manifest before and after the fixes |
| Prompt and reply scan | Checks one message with pattern rules and gives block, flag or allow |
| Coverage | Which risk list items have a rule, and which do not |
| Bring your agent | Audits a manifest you paste, read with a YAML parser |
| Eval | Scores the rules against stored answers |

## How the AI is kept honest

- **Rules in code raise the findings.** The model only writes the summary above them. The limit: the audit reads what the manifest says, so a tool marked with any network value other than external is not treated as reaching the internet.
- **The summary's number check is narrow.** A template is shown instead when the reply holds a run of digits that is not in the facts, or runs past 600 characters. The limit: it compares digit runs only. A wrong statement made in words, or from digits found elsewhere in the facts, passes.
- **A fix is checked before it is marked.** The app applies it alone to a copy and runs the audit again. It is marked re-checked only when that run shows the finding gone and nothing new. The limit: this does not show the real agent still works after the change.
- **The message scan uses no model.** Its 15 pattern rules are the whole test. The limit: a reworded attack can pass, and some rules, such as the key rules, are skipped when a message is marked as a prompt going in.

![The scan result for a message with a hidden order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-agent-risk-mapper/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  API --> A[Agent audit rules]
  API --> S[Message scan rules]
  API --> C[Coverage table]
  API --> E[Eval]
  A --> W[Summary writer]
  W --> G[Model gateway, optional]
  W --> T[Template]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Input checks | Pydantic, PyYAML |
| Page | One HTML file with its own script |
| Model | A chat gateway you point it at, optional |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8051.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn riskmap.api:app --port 8051
```

Set `LLM_GATEWAY_URL` for model-written summaries.

## Technical details

- **Audit rules.** Broad scopes (a bare star, admin, owner, root, or an ending of :* or .*), writes without approval, shared or long-lived credentials, a path to the internet for data labelled customer_pii, secrets, source_code, financial or health, untrusted content that can drive a write, code run with the sandbox setting off or missing, an audit log off or missing, and a call or spend limit missing or zero.
- **Credentials.** A life over 24 hours given as a number, or none stated, is a finding. The rules look at the credentials the manifest declares.
- **Privacy.** With a gateway set, the model is sent a fixed instruction and a line of facts: the agent name, counts, scores and the title and severity of the top finding. It also gets the visitor address in a request header.
- **Secrets in results.** The key, token, private key, social security number and email rules show a length instead of the matched text in their rows. Other rules quote the text they matched.
- **Mapping.** The OWASP and MITRE ATLAS links are the author's judgment.
- **Tests and data.** Run `pytest` for the rules, the eval floors and several routes. The eval set holds three agents, 14 attack messages and 14 harmless ones, written for this repo. It catches 12 of the 14 attacks.
- **Limits.** It does not find agents or call their tools. Some manifests, such as one with a quoted number of hours, get a server error instead of findings.
