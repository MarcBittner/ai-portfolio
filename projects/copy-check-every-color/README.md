# Which AI-written T-shirt lines may go live?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://copy-check-every-color-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI writes copy for one T-shirt in three online shops. The colors differ in fabric, so a line can be true
for the black shirt and false for the grey one. This page checks each line, fixes it from the fact sheet, or
hands it to you.

**Live demo: [copy-check-every-color-demo.tanglement.dev](https://copy-check-every-color-demo.tanglement.dev)**

The brand, the shirt and the shops are made up.

![The verdicts for three shops and the same words with two verdicts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copy-check-every-color/docs/screenshot.png)

## Try it

1. Press **Check the copy**. It reads "9 of 15 pieces may go live as written, 4 were corrected, 1 was removed, 1 waits for you." The same "100% Cotton" passes on the Black page of Shop B and is stopped in Shop A.
2. Under **Extra color on sale** choose **None**, then press **Approve the lines that passed**. The server refuses, because the color changed after the check.
3. Press **Check the copy**. Now 11 pieces may go live as written and 2 were corrected. The cotton lines pass again, word for word.
4. Press **Approve the lines that passed**. You see 13 lines with the fact behind each, and **Download the Shop B feed file**.
5. Open **How often is this right?** for the score and our mistakes.

## What it does

- **Color menu:** adds Heather Grey, Ash Grey, Safety Green or nothing to Black, White and Navy.
- **Three shop columns:** each title and line is Fine, Corrected, Removed or Needs you.
- **What shoppers ask:** six questions, answered from the page's words before and after.
- **Approval:** records lines, facts, versions and time, and makes a feed file.

Some drafted pieces were changed by hand so that there is something to catch. The page marks each.

## Why it is built this way

- **A claim is checked against every color it speaks for.** `reach.py` takes the colors a page sells, or the ones the sentence names.
- **A fix comes from the fact sheet, not a model.** `correct.py` builds the words, then the same check runs on them again. A title with no room for both fabrics loses the fabric.
- **Under 5 percent is written as "other fiber".** Ash Grey is 99% cotton, so "100% cotton" is still wrong.
- **What it cannot read goes to you.** Leftover words about fabric, numbers, tests or origin never pass silently.
- **The page calls no model.** The check has to give the same answer twice, so `LLM_GATEWAY_URL` is not used. The drafts are recorded answers of a Claude model.

The score uses 120 lines about 12 made-up garments, written by a model that did not see the checker.

| Way of checking | Wrong line let through, of 80 | Right line stopped, of 40 | Left to a person |
|---|---|---|---|
| List of forbidden words | 54 | 0 | 0 |
| List plus the product's main entry | 29 | 6 | 0 |
| This check | 2 | 0 | 37 |

Missed: "Water-repellent" and "a fit that never changes". No rule changed after the result.

![One line before and after, with the fact that decided it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copy-check-every-color/docs/detail.png)

## Who runs it this way

The shop rules are made up. The design follows these public documents, read on January 1, 2027. The build environment could not reach them again.

- [United States textile labelling rules](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-303): full fiber content at least once in an advertisement, "other fiber" under 5 percent, and imported or made in the USA.
- [A shopping feed's title rules](https://support.google.com/merchants/answer/6324415?hl=en): up to 150 characters, AI-written titles marked.
- [Search guidance on AI-written text](https://developers.google.com/search/docs/fundamentals/using-gen-ai-content) and [on products with colors](https://developers.google.com/search/docs/appearance/structured-data/product-variants).
- [An AI assistant's product feed format](https://developers.openai.com/commerce/specs/feed): one row for each color.

## Architecture

```mermaid
flowchart LR
  B[Plain page] --> A[FastAPI]
  A --> V[review.py]
  V --> C[check.py]
  C --> R[reading.py and reach.py]
  C --> X[correct.py]
  V --> J[(JSON files: sheet, shops, voice, drafts)]
  A --> S[count.py: score]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS, JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | JSON files |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/copy-check-every-color
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m colorcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in or cookie. The color choice travels with each request.
- **Limits:** English phrases only. No judgment of taste. Not legal advice.
- **Data:** all invented. The feed file is downloaded and sent nowhere.
- **Tests:** claim reach, corrections, refused approval, no answer file read.
- **Assumptions:** one page for all colors must hold for all of them. A fiber named without a percent is fine if every color has it.
- **Left out:** live writing, a box for your own copy, rankings and uploads, to keep one job.
- **Main choice:** fixed rules. A model as judge was not used, because its answer can change between runs.
- **At ten times the size:** facts would come from a product information system and text from the shops' own feeds. That is a plan and was not run.
- **People's data and legal duties:** none is held. A real seller stays responsible for fiber and origin statements.
