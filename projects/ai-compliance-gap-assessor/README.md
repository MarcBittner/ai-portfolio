# Compliance gap check for a planned product change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-compliance-gap-assessor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team plans a new feature, and someone has to find which security and privacy rules it
touches and what proof is missing. This app reads a short description of the change and lists
each gap with an owner and a deadline in days, for a person to sign off.

**Live demo: [ai-compliance-gap-assessor.demo.tanglement.ai](https://ai-compliance-gap-assessor.demo.tanglement.ai)**

The company, evidence and samples are invented.

![The findings for one change, with evidence for the first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-compliance-gap-assessor/docs/main.webp)

## Try it

1. Press **AI summaries for shared folders**, then **Assess this change**. The summary shows 17 controls, 9 of them needing work, with counts by priority and framework.
2. Press the first finding. You see the requirement, the matched words, the evidence on file, the framework references, the owner and the deadline in days.
3. Press **Draft wording with model**. When the gateway answers with a model, the page shows its ticket sentence, the check result and the model tier.
4. On each gap, press **Accept standard text**, **Save my edit** or **Reject finding**. When the last one is decided, press **Show memo**.
5. Open the **Evidence register** and **Eval** tabs.

## What it does

| Part | What it does |
|---|---|
| Assess a change | Findings, the detail of each one, the reviewer decision and the memo |
| Frameworks | For the current change, control and gap counts for each framework it touches |
| Evidence register | The made-up evidence items, with age and result |
| Eval | Scores the word matching on labelled change descriptions |
| Audit log | Reviewer decisions since the last restart, up to the latest 200 |

## How the AI is kept honest

- **Code decides the status.** The status and priority of a control come from the control list and the evidence register, not from the model. The limit: controls are picked by word matching, which can miss some and pick others wrongly.
- **A policy alone is not proof.** A control with a policy and no operating evidence is marked design only. A failed operating check is an exception, and a newest passing one older than 365 days is out of date. The limit: the register is written into the app.
- **The memo waits for decisions.** It is refused until each gap has one. The limit: there is no login, and the reviewer name is not checked.
- **Model wording is checked.** A draft is rejected if it lacks the control id or the deadline, or runs over 60 words. The limit: the figure check is loose, and the meaning is not checked.

![A model draft with the result of its check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-compliance-gap-assessor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> E[Trigger and assessment rules]
  E --> D[(Controls and evidence in JSON)]
  A -->|draft request| G[Model gateway]
  G --> V[Draft check] --> B
  B -->|decision| A --> M[Memo and audit list]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static HTML page |
| Data | JSON files for controls, evidence, samples and eval cases |
| State | In memory |
| Model | Optional, through a chat completions endpoint |
| Tests | pytest, plus an offline evaluation with a stored baseline |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-compliance-gap-assessor
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gap.evaluation
uvicorn gap.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key to turn on drafting.

## Technical details

- **Data:** 24 controls and 25 evidence items, all invented or paraphrased. The control text is not the text of any standard, and the references are indicative.
- **Frameworks:** AIUC-1, HIPAA, ISO 22301, ISO 27001, ISO 27701, ISO 42001, PCI DSS and SOC 2.
- **Priority:** criticality 3, 2 or 1 is multiplied by 2 for design only or out of date, or by 3 for missing or an exception. A score of 9 is P1 (30 days), 6 or more is P2 (60), and lower gaps are P3 (90). Ages are counted from a fixed date, 2026-11-30.
- **Eval:** 14 change descriptions, 8 for tuning and 6 held out. On the held-out set recall is 0.857 and precision 0.769. This shows the method on a small set, not accuracy on real changes.
- **Privacy:** there is no login. The audit list is shared by all visitors. A draft request sends the standard fix, its owner, the control id, the deadline and the visitor address the request reports to the gateway, not your change description.
- **Limits:** the page takes a description of 15 to 700 characters. The latest 60 assessments are kept. A restart clears them.
- **Not included:** reading evidence from real systems, or using a model to decide which controls apply.
