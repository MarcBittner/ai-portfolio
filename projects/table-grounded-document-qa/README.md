# Table-Grounded Document Questions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://table-grounded-document-qa.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)

When software reads a business report as plain text, it can lose the column headings, the page
break and the line that says "in thousands". Then it quotes a wrong number. This app reads the
tables from their layout, answers a question, and marks the cell the answer came from.

**Live demo: [table-grounded-document-qa.demo.tanglement.ai](https://table-grounded-document-qa.demo.tanglement.ai)**

All documents and figures are invented.

![One question answered three ways, with the cited cell boxed on page 2](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/table-grounded-document-qa/docs/main.webp)

## Try it

1. The page opens with a question about a row on page 2. **Plain text** says 908, which is wrong. **Layout + rules** and **Layout + PyTorch** say 908,000, and the cell is boxed on the page.
2. Press the "Two-cell calculation" button. Two cells are boxed, and the steps show the subtraction and the step from thousands to dollars: 32,000.
3. Set **Document** to **A style the model never trained on** and press "Totals row". The rules do not know this label and decline. The small trained model finds it: 9,311,000.
4. Press "Reworded row name". The question uses other words than the table, and both layout readings say **Not answered**. This is a known miss.
5. Go back to the first document, press **Download this PDF**, and pick that file in **Upload PDF**. Ask "What was Q2 revenue at Foxglove Park?" and press **Ask**. Both layout readings say 693,000.

## What it does

| Part | What it does |
|---|---|
| Answers | Shows three ways of reading the same file, with the steps |
| Cited page | Draws the page and boxes the cells behind the answer |
| Parsed tables | Shows the tables as the app understood them |
| Benchmark | Counts right answers by question type for two sets of generated reports |

## How the AI is kept honest

- **Table answers mark their cells.** The two layout readings give the page and the box, so a person can check them. A marked cell can still answer the wrong question: ask for an average, or name a year that is not there, and it may return a single value without a warning.
- **With no match, it declines.** If no row, column or sentence fits, it says so. But if you ask for a total at a place that is not in the report, it gives the grand total.
- **The trained model has one small job.** It says what each line is: heading, header, data, total or note. Plain code does the rest, and hand-written rules do the same job beside it. On restyled reports the model got 25 of 40 totals right and the rules got none.
- **The known misses are on the page.** The benchmark has a question type that both layout readings fail, 0 of 40. The reports come from one generator, so the scores compare the three readings and do not predict results on real reports.

![Two boxed cells and the steps of a subtraction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/table-grounded-document-qa/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[PDF] --> L[Lines and cells with positions]
  L --> R[Rules label each line]
  L --> M[Small trained model labels each line]
  R --> T[Tables, units and footnotes]
  M --> T
  T --> Q[Match row and column] --> A[Answer and boxed cells]
  P --> F[Plain text reading] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML page, no build step |
| Server | Python 3.12 in the image, FastAPI |
| PDF | pdfplumber for words and positions, pypdfium2 for page pictures, reportlab for the samples |
| Model | Two small layers, trained with PyTorch and run with NumPy |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
cd projects/table-grounded-document-qa
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m docqa.build artifacts       # trains the model and runs the benchmark
pytest
uvicorn docqa.api:app --port 8080     # http://localhost:8080
```

On Linux the default PyTorch download is large. `ci.sh` shows how to install the smaller CPU version first.

## Technical details

- **Privacy:** there is no sign-in. The last five uploads are kept in memory under a random id, and a restart clears them. Do not upload private files to the live demo.
- **Running without PyTorch:** it is needed for training only. The server loads the saved numbers, and trains at first start if they are missing.
- **Matching:** by words, with no language model. A row must be named as the table names it.
- **Uploads:** PDF files with text, up to 2 MB, 8 pages and 6,000 words. Scanned pages are refused.
- **Benchmark:** 40 reports in the training style and 40 restyled ones. The model was trained on neither.
- **Plain text:** a simple reading on purpose. It takes the closest line and picks a number from it, so a stronger text reader would do better.
- **Tests:** they cover tables that run over a page, units, footnotes, declined questions, uploads and broken files.
- **Not included:** scanned documents, sign-in and stored files.
