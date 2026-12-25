# CI/CD supply-chain guard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ci-cd-supply-chain-guard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company renting out Macs in the cloud must show customers that its software builds and
machines are safe. This app checks a sample, lists the problems with the evidence for each,
and maps them to security controls.

**Live demo: [ci-cd-supply-chain-guard.demo.tanglement.ai](https://ci-cd-supply-chain-guard.demo.tanglement.ai)**

The company, its machines, its people and its keys are invented.

![A finding with the workflow lines that show it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-cd-supply-chain-guard/docs/main.webp)

## Try it

1. On **Scan**, press **Run scan**. A trace shows checks and tool calls, ending with 12 findings.
2. On **Findings**, press the CI-01 row. A build runs a stranger's code while holding a secret; three lines show it. **Considered and cleared:** lists three look-alikes.
3. Open **Evidence pack**. It reads "3 passing, 6 failing, 2 not assessed". Press **Download Markdown**.
4. On **Fleet change**, press **Reset all approvals**, then CHG-101. With the what-if box unticked, **Approve as security** is refused. Tick **what-if: FLEET-02 is fixed**, press **Approve as security**, **Approve as fleet lead**, then **Execute (simulated)**.
5. On **Guard**, press **Read customer workloads** to see it blocked.

## Screens

| Screen | What it does |
|---|---|
| Scan | Inventory, live trace, kill switch, control status |
| Findings | Severity, evidence and a proposed fix |
| Work queue | Fixes ranked by risk removed against friction |
| Evidence pack | SOC 2 style controls (own wording) with records |
| Fleet change | Threats, required approvers, audit list |
| Ask | Answers a customer's security question |
| Guard | Tests the limits on the scan |
| Eval | Scan results next to a keyword search |

## How the AI is kept honest

The scan is ordinary code. A language model is optional. It words some Ask answers, finding explanations and change summaries.

- **The findings come from fixed checks, not a model.** Twelve checks choose each finding and its severity. Limit: a check sees only its own patterns. A shasum -c line clears a download in that workflow, even if it checks another file.
- **Quoted evidence is looked up a second time.** Each finding is labelled verified or unverified. Limit: the lookup reads the same loaded data, so it confirms the quote, not the conclusion.
- **The scan's tool calls pass one gate.** It refuses write tools, scopes outside its list and calls over the budget. Limit: it covers tool calls, not the code that reads sample files to quote them.
- **Model text is checked before it is shown.** On Ask, an answer with no bracketed id is dropped. A digit run absent from the facts sent also drops it. Explanations are filtered for listed words such as "critical" or "approve". Limit: other spellings pass these checks, and truth is not tested.
- **Approval rules are code.** An approval under the proposer's or an agent's name is refused. Policy denies the secure boot downgrade. Limit: with no sign-in, a visitor can act as any approver or tick what-if.

Ask matches words, not meaning. "Do you encrypt customer data at rest?" returns control statuses that do not answer it.

![A fleet change that the approval gate refuses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-cd-supply-chain-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Scan: 12 checks]
  R --> G[Guard] --> D[Sample files and records]
  R --> F[Findings]
  F --> P[Evidence pack and Ask]
  F --> C[Change gate]
  A -.optional.-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Screen | One static HTML page |
| Data | Sample files and `seed.py`; state in memory |
| Model | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or later. Then open the address that Uvicorn prints.

```bash
cd projects/ci-cd-supply-chain-guard
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src python -m supplychain.evaluate
pytest -q && python -m ruff check src tests
PYTHONPATH=src uvicorn supplychain.api:app --port 8102
```

## Technical details

- **Privacy:** with a gateway set, model options send it text and your network address. With **phrase with model** ticked, that can include your question. Opening the Eval tab sends it the CI-01 finding text.
- **Shared state:** visitors share approvals.
- **No model:** without a gateway, code writes the explanations and answers.
- **Masking:** cloud key ids starting `AKIA` are masked in quoted workflow lines.
- **Eval:** 12 planted problems, typed by hand. The scan reports those and none of the three look-alikes; a keyword search finds 5. It guards against regressions, not accuracy elsewhere.
- **Not included:** uploads, live build or device connections, applying fixes. After a full scan, two controls show as not assessed.
