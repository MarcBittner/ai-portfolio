# Which pay statement reader is safe to ship?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://income-doc-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776ab)
![PyTorch](https://img.shields.io/badge/PyTorch-ee4c2c)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![Pydantic](https://img.shields.io/badge/Pydantic-e92063)

A lender reads pay statements to check a borrower's income. The model that scores best on clean pages can fail badly on a photocopy. This lab shows that failure on small models and checks a candidate against the model in use before it ships.

**Live demo: [income-doc-lab-demo.tanglement.dev](https://income-doc-lab-demo.tanglement.dev)**

All statements are synthetic.

![A pay statement read by a model with wrong values marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/income-document-multimodal-lab/docs/main.webp)

## Try it

1. Under "1. Read a pay statement", keep Statement 1, choose **Text + layout + image** and press **Read statement**. All 7 fields are right.
2. Tick **Shading lost, as on a photocopy** and press **Read statement** again. This period's gross and the year-to-date gross are read from each other's columns, and 4 fields go to a person.
3. Under "3. Try to ship one", press **Run the release gate**. The result is "Blocked", with the slices that got worse.
4. Set the candidate to **Text + layout + image, trained on damaged scans too** and run the gate again. It ships.
5. Press **Score the selected model on 40 new pages**. It scores the model from step 1 on fresh pages, clean and with the shading lost.

## What it does

| Part | What it does |
|---|---|
| Read a pay statement | Shows the page, the fields read, which inputs changed each choice and which fields go to a person |
| Compare the approaches | A table of hand-written rules and five trained models on four slices of 200 test pages |
| Try to ship one | Compares a candidate with the model in use and says whether it ships |
| Check it on fresh pages | Scores the selected model again, on the server |

## How the AI is kept honest

- **A candidate is judged slice by slice.** The slices are seen layouts, a new layout, lost shading and grainy scans. A rise in wrong values above 0.2 points, or a fall in fields read above 0.5 points, blocks it. Limit: the gate compares results saved at training time and does not run the models again.
- **The sums are checked when you read a statement.** Gross minus deductions must equal net to within a cent, and year to date may not be smaller than this period. Limit: a wrong value can pass. On Statement 4 with the shading lost, Text + layout + image accepts one wrong year-to-date value. The table, the gate and the fresh-page score do not use this check.
- **Thresholds for the trained models come from separate validation pages.** They are not tuned on the test pages. Limit: for four of the five models the chosen threshold is zero, so low confidence sends nothing to a person there.
- **Training on damaged copies fixes the shading failure.** Wrong values on lost shading fall from 31.8% to 0.6%. Limit: it trains on the same two kinds of damage the test uses, so it says nothing about other kinds.

![The release gate blocking a candidate, with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/income-document-multimodal-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Synth[Page generator: words, boxes, image] --> Model[Text, layout and image inputs, transformer]
  Model --> Score[Score and threshold]
  Score --> Card[Saved results]
  Card --> Gate[Release gate]
  Page[One HTML page] --> API[FastAPI]
  API --> Model
  API --> Gate
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Models | PyTorch, NumPy |
| Page images | Pillow |
| Web | FastAPI, Pydantic |
| Page | One HTML file, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. On Linux the default PyTorch download is several gigabytes.

```bash
cd projects/income-document-multimodal-lab
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn incomedocs.api:app --port 8080
```

Then open port 8080 on your machine in a browser.

## Technical details

- **Model:** for each word, a character convolution, a small network over the box position and a small image network over nearby pixels. A two-layer transformer then reads the page. The full model has 126,696 parameters.
- **Input:** the words and their boxes come from the generator. There is no OCR step, so shading and grain change only the pixels.
- **Training:** 96 labelled pages with seed 7. The pretrained variant also uses 1500 unlabelled pages. `python -m incomedocs.train` rebuilds the checkpoints.
- **Privacy:** the app takes no uploads. It reads four built-in statements and generated pages.
- **Tests:** they score the saved models on seen layouts and lost shading against the saved numbers, and cover the gate and the sum check.
- **Not included:** real documents. These are small models trained from scratch on generated pages, and the numbers say nothing about real statements.
