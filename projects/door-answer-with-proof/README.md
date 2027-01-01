# Does the door on site match the drawings?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://door-answer-with-proof.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude](https://img.shields.io/badge/model-Claude-D97757)

A builder asks if a door on site is what the drawings ask for. Each sentence of the answer points to the place that proves it. Without proof, the page says "cannot be told yet".

**Live demo: [door-answer-with-proof.demo.tanglement.ai](https://door-answer-with-proof.demo.tanglement.ai)**

The building, drawings, rules and pictures are made up. The pictures are drawn, not photographs.

![An answer with numbered boxes on the drawing, the rule and the picture](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/door-answer-with-proof/docs/screenshot.png)

## Try it

1. Keep the first **Question**, "Is the fire door on level 2 the one the drawings ask for?", and press **Ask**. The answer is **No.** The schedule asks for 90 MIN and the label on the door says 45 MIN, each with a numbered box.
2. Under **What it may look at**, untick **Picture 2: label on the stair door edge** and press **Ask**. The answer becomes **Cannot be told yet.** and says what is missing.
3. Choose "Is the electrical room door as wide as the drawings ask?", untick the floor plan and **Picture 4**, and press **Ask**. One sentence is struck out, with the reason.
4. Scroll to **How often is it right?** for the counts over 40 test questions.

**Start over** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Question | Eight yes-or-no questions about three doors |
| What it may look at | A tick box beside each sheet, rule page and picture |
| Answer | One or two sentences, each with a boxed crop of its source |
| How often is it right? | The test counts and how well the boxes fit |

## How the AI is kept honest

A Claude model wrote each answer once, while this was built.

- **The model sees only what is ticked.** Each set of ticks has its own recorded answer.
- **Every box must hold what was read.** Code knows where each word and object was drawn, and compares.
- **A number needs its own box.** A width or a rating in a sentence must appear in that sentence's proofs.
- **A struck sentence takes the answer with it.** The page shows the line through it and answers "cannot be told yet".
- **The limits are counted.** The check does not test the reasoning. On the 40 questions: 28 right, 0 wrong, 10 rightly not answered, 2 wrongly not answered. 155 of 155 boxes overlap by half or more, 90 % on average.

![A sentence struck out because its boxes do not show the number](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/door-answer-with-proof/docs/detail.png)

## Who runs it this way

The method follows [VISA: Retrieval Augmented Generation with Visual Source Attribution](https://arxiv.org/abs/2412.14457). A vision model reads page pictures, answers, and draws a box around the source. A box is correct at an overlap of 0.5 or more. It may answer "No answer". No model is trained here.

[A paper on finding pages by their picture](https://arxiv.org/abs/2407.01449) returns pages, not regions, so it is not used.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Recorded answers]
  A -. optional .-> M[Model gateway]
  R --> C[check.py: boxes, words, numbers]
  M --> C
  P[plan.json] --> D[render.py: pictures and true boxes]
  D --> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript, boxes drawn as SVG |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | JSON and PNG files in the package, no database |
| AI | Recorded Claude answers; optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/door-answer-with-proof
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m doorproof
```

Then open http://localhost:8080. To redraw the pictures, install `.[draw]` and the DejaVu fonts, then run `python scripts/render.py`. `python scripts/record.py` asks only for missing answers and needs the `claude` command.

## Technical details

- **Privacy:** no sign-in, no uploads, no typed text. Ticks live in your browser, so visitors do not see each other.
- **Live model:** if `LLM_GATEWAY_URL` is set, **Ask** sends the ticked pictures and the question to it. The same code checks the reply. Otherwise the recorded answer is shown, and the line under it says "recorded".
- **Tests:** the checking rule, the four counts, every recorded choice and both model paths.
- **Assumption:** the evidence for each question was picked by hand.
- **Left out:** search across sheets, photographs and 3D models.
- **Main choice:** the model reads pixels and code checks its boxes. The option not taken was to give it the element list as text, which would make box fit meaningless.
- **Map fix:** a first run struck correct boxes on column headings because the true-box list lacked them. The list was completed; no answer was asked again.
- **At ten times the size:** pages must be found before they are read, and answers cannot all be recorded ahead.
- **People's data:** none is held. Real site pictures could show people, which brings privacy law duties on consent, access and deletion.
