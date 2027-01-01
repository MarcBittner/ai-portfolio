# Check the other firm's shelf before you buy

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shelf-before-purchase-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Three firms number breathing supplies three ways, so one orders what lies on another's shelf. This app joins their lists, says how much of this month's order can wait, and asks about doubtful lines, biggest money first.

**Live demo: [shelf-before-purchase-check-demo.tanglement.dev](https://shelf-before-purchase-check-demo.tanglement.dev)**

The three firms, their lists, products, stock, prices and orders are made up.

![What can wait and the question with the most money](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shelf-before-purchase-check/docs/screenshot.png)

## Try it

1. Press **Put the three lists together**. $996,468 of this month's purchase can wait, it may be up to $1,276,233, and 97 questions are open.
2. The top question shows two child breathing circuits. Only one names the tube length. Press **Same product**. The first figure moves to $1,042,834.
3. The next question is about two adult circuits. Press **Not the same**. The upper figure falls to $1,250,745 and 95 questions are open.
4. Under **Your answers**, press **Take back** twice. Every figure is what it was in step 1.
5. Under **For purchasing: what can wait**, press the first product. You see each firm's number, shelf, use, sales, planned purchase and why they are one product.

## What it does

| Part | What it does |
|---|---|
| The sentence on top | What can wait by the rules and your answers, and the most it could be |
| The question | Two lines side by side: what agrees, what differs, what one does not say |
| Your answers | Takes any answer back |
| For purchasing | A list to copy, with each product's old numbers |
| How often the rules are right | The result on products the rules' words never saw |
| Check | Shelf pieces and dollars before and after joining |
| How this was worked out | The four SQL files and the rules in words |

"Show me around" is a tour. "Reset sample data" starts over.

## Why it is built this way

- **Pieces first.** One firm counts pieces, one cases, one both. A case size that two places state differently, or that the price contradicts, becomes a question. A line with no size stays out of the dollars and is counted on the page.
- **A difference keeps lines apart.** Patient size, connector width, tube length, filter, sterile, latex and single use are read from each description. The same barcode or a relabel record joins two lines, but not across such a difference.
- **A group holds no contradiction.** If A matches B and B matches C while A and C differ, none are joined and one question shows all of them.
- **The range is tried, not estimated.** Within each group of linked questions every allowed combination of answers is run through the purchase SQL.
- **The test is published as it came out.** On the half of the products kept back (400 pairs that are the same): 304 joined by itself, 88 asked about, 8 missed, 2 joined wrongly. Asked by money, 22 questions settle four fifths of the open money. In list order it takes 204 of 232.

![Two lines side by side with the dollars that hang on them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shelf-before-purchase-check/docs/detail.png)

## Who runs it this way

- [splink](https://pypi.org/project/splink/), a public record-linking library, links records that share no identifier.
- [dedupe](https://pypi.org/project/dedupe/), another, learns from answers that people give.
- [python-stdnum](https://pypi.org/project/python-stdnum/) checks a barcode's last digit with weights 3 and 1. The app writes the same rule itself.

## Architecture

```mermaid
flowchart LR
  L[Three lists and relabel records, CSV] --> R[read.py: properties]
  R --> E[engine.py: links, questions, groups, range]
  E --> S[(SQLite: pieces, join, purchase, totals)]
  S --> W[web.py] --> P[Page]
  K[Answer key] --> C[count.py] --> W
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library, `http.server` |
| Data | SQLite in memory, built again at each press |
| Page | Plain HTML, CSS and JavaScript |
| AI | None. Fixed rules |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/shelf-before-purchase-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m shelfcheck
```

Then open http://localhost:8080. `python -m shelfcheck.maker` writes the invented lists again.

## Technical details

- **Privacy:** no sign-in, and nothing is stored. Answers stay in the browser's address and go with each request.
- **Limits:** a request is at most 40 KB with 400 answers. Three runs work at a time.
- **Speed and memory:** one press took 0.3 to 0.6 s. The process used 30 MB at rest and 50 MB under twelve requests at once.
- **Data:** 1,200 lines and 36 relabel records, made by `maker.py` from a fixed seed. Nothing that matches lines imports it or reads the answer key.
- **Fairness of the test:** one author wrote the maker and the rules, so this is not an outside test. Words and question limits were set on the first half. One fix to the price check was made after looking at all lines, without the key.
- **Tests:** units, properties, groups, the range against every combination, order and take back, the totals check, and refused requests.
- **Assumptions:** each firm lists a product once. "Same" means the same version of the same product, not a stand-in. A firm buys up to eight weeks of use. Spare pieces cover the dearest order first.
- **Left out:** customers and vendors, expiry dates, moving stock, and any AI. Expiry must be checked before goods move.
- **Data lake:** the SQL should carry over to Databricks with changes. It has not been run there.
- **Main choice:** written rules with reasons. Not taken: a trained similarity score, which is harder to explain line by line.
- **At ten times the size:** pairs grow with the square of the lines of one kind. Lines would need narrower groups first, and results would be kept between presses.
- **People's data:** none. The lists hold products only, so no duty about personal data arises.
- **Not a ruling:** no compliance claim and no clinical advice.
