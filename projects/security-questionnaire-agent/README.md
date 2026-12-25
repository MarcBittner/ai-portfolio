# Security questionnaire agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-questionnaire-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Customer security questionnaires ask the same things again and again, and a wrong answer
is costly. This app answers from a company's written policies, shows the sentences it used,
and hands a question to a person when the policies do not clearly cover it.

**Live demo: [security-questionnaire-agent.demo.tanglement.ai](https://security-questionnaire-agent.demo.tanglement.ai)**

The company, its ten policy documents and the past answers are invented.

![The sample questions with status and confidence, and one answer with its source](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-questionnaire-agent/docs/main.webp)

## Try it

1. Press **Run the 12-question sample** and select the question about encryption at rest. The cited sentence is highlighted in its policy section.
2. Select the FedRAMP question. It is abstained and added to the review queue.
3. Select the question about TLS 1.0. An older approved answer said yes, is more than a year old and is not reused. The answer says no.
4. Open **Review queue**, type a correct answer for the FedRAMP item and press **Save correction**. Run the sample again and it is reused.
5. Select an answered row from the policies and press **Draft with model**, then open **Eval** for the measured results.

## Screens

| Screen | What it does |
|---|---|
| Questionnaire | Runs the sample or your own question and shows answer, confidence, source and trace |
| Review queue | Approve, correct or reject open items, with a log of decisions |
| Eval | Four retrieval setups compared on 38 labelled questions, and a pass or fail gate |
| Sources | The policy sections with their review dates |

## How the AI is kept honest

- **Code decides whether to answer.** Retrieval, confidence and source age give the first status of answered, review or abstained. The limit: it matches words, so it can misjudge a question, and a model that finds nothing can still send an answer to review.
- **Old sources are not trusted.** A section not reviewed for more than a year is not answered from retrieval alone. The limit: a fresh approved library answer for the same question still answers it.
- **Model drafts are screened.** A draft needs at least one citation that exists, and its figures and codes such as AES-256 are matched against the cited text. The limit: the match is narrow, so wrong names and wording, numbers in words and part of a longer number can pass.
- **It works without a model.** The answer is then the best sentences from the policy, or an approved answer. The limit: it cannot combine several documents.

![The review queue with open items and the decision log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-questionnaire-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  K[Policy documents] --> R[Redact and index]
  R --> D[Decide]
  A --> D
  D --> Q[Queue and library in SQLite]
  D -->|optional| M[Model gateway]
  M --> C[Citation check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Retrieval | BM25 and hashed character trigrams, written in the project |
| Storage | SQLite |
| Page | One static HTML file |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-questionnaire-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m sqa.evaluation
uvicorn sqa.api:app --port 8000
```

Then open http://localhost:8000 in a browser. Without `LLM_GATEWAY_URL` no model is called.

## Technical details

- **Confidence:** 0.8 times the weighted share of question words found, plus 0.2 times agreement of the two retrievers. By score alone it can answer from 0.62, goes to review from 0.45 and abstains below that. An approved answer can override the score.
- **Unknown names:** some acronyms and product names that appear in no document make it abstain.
- **Reuse:** an approved answer can be reused when its question is at least 0.6 similar, it is no more than 365 days old and, if it names a source section, retrieval found that section.
- **Redaction:** email addresses, long phone numbers and IPv4 addresses in the policy text are replaced before indexing.
- **Eval limit:** 38 questions, 30 answerable and 8 not, on a small invented set. Thresholds were tuned on part of them.
- **Privacy:** the queue and library are shared by all visitors and reset on restart. When you ask for a model draft, the question and evidence are sent to the gateway with a visitor address.
- **Not included:** sign-in, reading PDF or spreadsheet questionnaires.
