# Regulatory review copilot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://regulatory-review-copilot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

People who review drug-development filings have to find facts across many documents and prove
where each one came from. This app answers with a page and character citation, and queues
thinly supported questions for an expert while the queue has room.

**Live demo: [regulatory-review-copilot.demo.tanglement.ai](https://regulatory-review-copilot.demo.tanglement.ai)**

The drug, documents and people are invented.

![Extracted terms with citations and the source page highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulatory-review-copilot/docs/main.webp)

## Try it

These steps assume a fresh server, with room in the shared queue.

1. The **1 Extract terms** tab is open. Press **Extract**. Nine of ten terms fill in, and the pediatric dose goes to the expert. Press a source button to see the cited characters highlighted.
2. Open **2 Ask a question** and press **What is the pediatric dose?** You see "Not found in the bundle" and the reason.
3. Open **3 Expert review**. On that question, press **Confirm not in bundle**. The decision shows in the audit log.
4. Open **4 Eval and gate**. Scores appear for the current setup and five changed ones. Three of the changes are marked blocked.

## Screens

| Screen | What it does |
|---|---|
| Extract terms | Looks for ten key terms and shows a source for each one found |
| Ask a question | Guided or typed questions, answered offline or by a model |
| Expert review | Items to approve or correct, and an audit log |
| Eval and gate | Scores for each changed setup, and a breakdown of the current one by document type and expert feedback |

Alongside the four tabs, a source viewer highlights the cited span, and a list shows the nine documents with their scan repairs and redactions.

## How the AI is kept honest

- **A model's quote is checked against the text.** The model answer is shown only if its quote is in the cited passage and contains the answer. The limit: this shows the words exist, not that they answer your question.
- **Thin evidence gets no answer.** The best passage must reach a score of about 75% on matched key words. The limit: some words are left out of the score, a model may cite another passage, and a wrong answer can pass, as when "maximum daily dose before Amendment 2" returns the newer 150 mg.
- **Newer versions can outrank older ones.** For a question read as asking for a number or date, matching documents of one family are compared and the newest is cited. The limit: other wording, or a model's choice, can still cite an older one.
- **Some personal data is redacted before indexing.** Patterns replace email addresses and numbers shaped like 123-45-6789 or 415-555-0142. The limit: other formats pass, and names stay.
- **Changed setups are scored against a baseline.** Lower recall or precision, or more false positives, marks a change blocked. The limit: equal overall scores can pass, and after expert cases exist the baseline is rerun from the current setup.

![The eval gate with three changes blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulatory-review-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Documents] --> I[Repair and redact] --> X[Search index]
  B[Browser] --> A[FastAPI app]
  A --> P[Pipeline: retrieve, extract, verify]
  P --> X
  P -.optional.-> G[Model gateway]
  A --> S[(SQLite store)]
  A --> E[Eval and gate]
  E --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Search | BM25 and hashed-feature embeddings, written in Python, then a rerank |
| Store | SQLite, in memory by default |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Page | One static HTML file with an inline script |
| Tests | pytest, and a Playwright walk script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/regulatory-review-copilot
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m regreview.evaluate
uvicorn regreview.api:app --port 8080
```

Open port 8080. The default answer engine is offline and needs no key.

## Technical details

- **Privacy:** there is no sign-in. Queued questions and the audit log are visible to all visitors, so type nothing private. When the evidence passes the threshold, the model engine sends the question, a few passages and the visitor's address to the gateway.
- **Limits:** the review queue holds 300 items. The answer key was written with the documents, so the eval finds regressions, not accuracy on new files. One storage temperature question is missed in the baseline.
- **Scan:** the scanned report is text with a letter O where a zero belongs, and a rotation flag. A rule repairs it. No image OCR runs.
- **Model fallback:** with a well-formed address, an unreachable gateway falls back to the offline extractor, as does a text reply with no readable JSON object, and the page says so. Some malformed responses end in a server error.
- **Not included:** file upload. The documents are fixed in `src/regreview/corpus.py`.
