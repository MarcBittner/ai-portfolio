# Can you trust the model that grades the answers?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-answer-judge-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)

A campaign research team wants AI answers about which message moves which voters, and a second
model, the judge, to grade them. This app checks whether the judge agrees with human-style
ratings, and whether it still does after the writing model changes.

**Live demo: [campaign-answer-judge-demo.tanglement.dev](https://campaign-answer-judge-demo.tanglement.dev)**

All data is invented, including the raters. The two writing models are rules, not language models.

![The judge agreement screen with one row per rubric line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-answer-judge/docs/main.webp)

## Try it

1. The page opens on **Judge agreement** with **Writer model** set to **Model A (in production)**. A green box says the judge can be used.
2. Set **Writer model** to **Model B (candidate)**. The box turns red and names three rubric lines.
3. Press **Add 80 labelled Model B answers and retrain**. The box turns green.
4. Open **Check answers**. Change a label on a card and press **Save my label and retrain**. The button then reads "In training. Update my label".
5. Open **Optimize context** and press **Search 24 context settings**. With the labels from steps 3 and 4, raters pass far more held-out questions with the chosen settings than with the starting ones.

## Screens

| Screen | What it does |
|---|---|
| Judge agreement | Judge against raters for accurate, grounded and useful, beside rater against rater |
| Check answers | Test answers, including ones you have labelled, with their source, the judge's score, the rater votes and a label you can set |
| Optimize context | Tries 24 combinations of four writer settings and shows the judge's and raters' pass rates |

## How the AI is kept honest

- **Agreement is measured with Cohen's kappa, not accuracy.** On Model A's test answers, a judge that passed everything would be right 54% to 83% of the time, depending on the line, and score a kappa of zero. The box is green when each line's single estimate reaches 0.70. The 95% range is shown but does not affect the verdict.
- **Test questions start outside training.** The split is by issue and audience. A label you save moves that answer into training and out of the agreement test, while other answers to the same question stay in it.
- **The context search picks on one group of questions and reports on another.** For the reporting group, the raters' pass rate sits beside the judge's. With the 80 Model B labels, the judge has trained on some answers to the questions used for picking.
- **Temperature scaling is reported, not assumed to help.** The page shows calibration error before and after. With no added labels, it goes up on Model A's accurate line.

![Answer cards with the judge's score beside the rater votes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-answer-judge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Agreement and search]
  R --> J[PyTorch judge]
  R --> W[Rule-based writers]
  W --> S[(SQLite in memory)]
  J --> S
```

The writers retrieve sources from the message-test table by TF-IDF cosine similarity. The judge scores each answer from eight computed checks, such as whether the figure matches its source, plus hashed words from its text.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Judge | PyTorch on CPU: one hidden layer plus a linear shortcut, three outputs |
| Data | SQLite in memory, filled with SQL at start |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/campaign-answer-judge
python3 -m venv .venv
. .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[dev]"
pytest -q
python -m answerjudge   # open http://127.0.0.1:8080
```

## Technical details

- **Privacy:** saved labels live in the page and are sent with each request. The server also holds them in an in-memory cache of trained judges and writes them to no file. Reloading clears them from the page.
- **Limits:** the server accepts up to 40 labels of your own, and 0, 40 or 80 Model B training labels. The page stops adding new labels at 40. Three raters are simulated by adding noise to a rule that knows the right answer.
- **Data:** message-test results for eight issues, generated by hashing, so each run is the same.
- **Model:** the judge is a small network, trained on the server and cached by label set. No language model is called.
- **API:** FastAPI's own pages are at `/docs`.
- **Tests:** they cover source filtering, agreement passing on Model A, failing on Model B and passing again with labels, the held-out rule, the search and the API.
- **Not included:** real raters, a language-model judge, fine-tuning and sign-in.
