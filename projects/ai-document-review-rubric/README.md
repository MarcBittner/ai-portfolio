# AI document review rubric

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-document-review-rubric.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Engineering documents written with AI help can look finished and still be wrong. This app
reviews design docs, API specs, migration plans and runbooks, points at lines to fix, and
measures how good the reviewer itself is.

**Live demo: [ai-document-review-rubric.demo.tanglement.ai](https://ai-document-review-rubric.demo.tanglement.ai)**

The documents and their labels are invented.

![A migration plan with the reviewer's findings beside the label](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-document-review-rubric/docs/main.webp)

## Try it

1. Open the page. A migration plan says five phases but lists four. The finding is on the right, beside the label. Press **Write feedback** to have a model phrase it.
2. Open the **Eval run** tab and press its run button for scores by document type and the confusion counts.
3. Open **Failure clusters** to see what the reviewer got wrong, grouped by defect. **Add as test case** writes a new labelled document of that kind.
4. Set the reviewer at the top right to rubric-v3-fast and open **Gate**. It is blocked and names the document types that lost recall.
5. Open **Try your own**, choose the document type, paste a document and press **Review**.

## Screens

| Screen | What it does |
|---|---|
| Review a document | The text, the reviewer's findings and scores, and the label |
| Eval run | Accuracy, recall, precision and agreement for the chosen reviewer |
| Failure clusters | Misses and false alarms grouped by defect |
| Gate | Pass or block against the baseline reviewer, with recent runs |
| Try your own | The same checks on pasted text |

## How the AI is kept honest

- **Code finds the problems, the model writes them up.** The checks are plain rules such as a count that does not match its list or a missing rollback section. A model only phrases feedback when asked, from the first five findings.
- **The model's citations are checked.** Only ids written like [F1], one per bracket, are read. The answer is replaced by templated text if none is found, or one found does not exist. What it says about a cited finding is not checked.
- **The reviewer is scored against labels.** There are 60 documents. Their labels come from the generator that planted the defects, standing in for human reviewers, so the scores show how well rules match planted problems.
- **A weaker reviewer is blocked.** The gate fails if defect recall for a document type drops more than 0.05 below the baseline, or agreement (Cohen's kappa) is under 0.60. The baseline itself is under that bar.
- **The false-claim check is a short list.** It knows six phrases. Other false statements pass.

![The gate blocking the faster reviewer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-document-review-rubric/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Document] --> C[Rule checks]
  C --> F[Findings and scores]
  F -->|on request| M[Model gateway]
  M --> V[Citation check]
  L[Labelled documents] --> E[Eval]
  C --> E
  E --> G[Gate]
  E --> S[(SQLite run history)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | JSON files and SQLite |
| AI | Optional chat completions gateway for wording |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. Set `LLM_GATEWAY_URL` for model wording.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/docreview eval --candidate rubric-v2   # exit 0, gate passes
.venv/bin/uvicorn docreview.api:app --port 8080
```

## Technical details

- **Reviewers:** `rubric-v1` is the baseline, `rubric-v2` adds the claim list and tolerates more vague wording, and `rubric-v3-fast` skips count, downtime, reference and missing-section checks on plans and runbooks.
- **Checks:** counts, downtime totals, references, endpoint lists, status codes, repeated p99 figures, required headings, vague phrases, long sentences and the claim list.
- **History:** runs and added cases from the page go to a SQLite file, set by `DB_PATH`, and are shared by everyone using the same server.
- **Limits:** the documents are short and templated. A gateway reply with an unexpected shape may cause a server error.
