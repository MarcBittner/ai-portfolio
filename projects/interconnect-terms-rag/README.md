# Which contract term governs today?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://interconnect-terms-rag.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A solar project is financed on its contracts, and the term that counts may sit in a second
amendment or on a scanned page turned sideways. This app reads ten project PDFs, works out what
each term is today, cites the page and sentence, and shows whether the offtake deadline is at risk.

**Live demo: [interconnect-terms-rag.demo.tanglement.ai](https://interconnect-terms-rag.demo.tanglement.ai)**

All documents and market data are synthetic.

![The table of governing terms with their source pages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interconnect-terms-rag/docs/main.webp)

## Try it

1. Click **Rent escalator**. The history shows the original 2.0%, the signed amendment at 2.5% that governs, and an unsigned draft at 3.5% that is ignored. Click a source to read the page.
2. Under **Ask the documents**, press **Ask**. Then press **What is the cap on curtailment compensation?** and it is not found.
3. Press **Try to slip a wrong answer past the checks**. A stale clause, a wrong number and an invented sentence are each blocked.
4. Press **Assess**, then untick **read the scanned amendment** and press it again. The project moves from past its offtake deadline to 90 days ahead.
5. Press **Newest file wins, signed or not**. The gate fails and names the question classes that broke.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| The governing terms | Value and source for each term, with the older versions |
| Ask the documents | A free question, the model's answer and the checks on it |
| What it means | Days of margin, chance of a miss, expected damages and a market comparison |
| The gate for every change | Questions scored by class, with shortcut changes to try |
| Expert correction becomes a test case | A reviewer's value joins the gate |

## How the AI is kept honest

- **Code picks the governing document.** Signature status, dates and amendment order are read by rules, with no model. Limit: the patterns were written against these ten documents.
- **A model reply counts as an answer only after six checks.** Limit: they compare text, so a wrong answer can pass, for example with a shortened quote.
- **Some identifiers are masked before a model call.** Patterns cover email addresses, common US phone formats, account numbers written one set way and one fictional landowner name, and the page shows the masked prompt. Limit: other names, letter cases and formats pass through.
- **Changes are scored by question class.** A wrong answer in a class, or fewer right than the saved baseline, fails the gate. Limit: the 20 questions test the rules, not the model, and were written with them.

![The history of one term, showing what governs and what is ignored](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interconnect-terms-rag/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Ten PDFs] --> I[Text and OCR] --> T[Terms and governing rules]
  I --> S[Page search] --> M[Model gateway] --> C[Six checks]
  T --> C
  T --> K[Deadline risk model]
  T --> G[Gate questions]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Documents | pypdf, Pillow, and tesseract for the scanned page |
| Search | BM25 written in the project |
| Risk | scikit-learn gradient boosting on synthetic project history |
| Model | Reached through a chat gateway set by `LLM_GATEWAY_URL` |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Tesseract is optional; without it a saved copy of the scan's text is used and labelled.

```bash
cd projects/interconnect-terms-rag
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
python -m ictrag.evalrun
pytest -q
uvicorn ictrag.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser.

## Technical details

- **Model off:** without a gateway, free questions are marked for an expert and the other parts still work.
- **Privacy:** there is no sign-in and questions are not saved. When a page matches, the question and up to two retrieved pages go to the model after masking, with a visitor id taken from the request.
- **Risk figures:** the risk model is trained on invented history. The page shows its Brier score on held-out synthetic projects.
- **Limits:** a question is 3 to 300 characters.
- **Not included:** handwriting and redline layouts, learned extraction, user accounts and saved results.
