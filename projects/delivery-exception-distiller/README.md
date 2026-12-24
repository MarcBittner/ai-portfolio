# Delivery exception distiller

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delivery-exception-distiller-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A parcel carrier's drivers type a short note when a stop goes wrong. The note decides what
happens next: text the customer, fix the address, open a claim or send a person. Keyword rules
often get it wrong, and asking a large language model about every note costs money. This demo
trains a small model to take over, and lets it go live only if it passes a test.

**Live demo: [delivery-exception-distiller-demo.tanglement.dev](https://delivery-exception-distiller-demo.tanglement.dev)**

All notes, prices and volumes are invented, and the large model is a stand-in.

![The comparison table, the training data and a release that passed its gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-exception-distiller/docs/main.webp)

## Try it

1. Press **Train: distill only**. After a few seconds the gate reads "BLOCKED". It misses a safety note and passes too many notes back to the large model. **Ship release** stays grey.
2. Press **Train: distill and fine-tune**. The gate reads "PASSED". Press **Ship release**, and the live model changes to "Distilled + fine-tuned".
3. Under **4. Route a driver note**, press **Route note**. The sample note mentions a loose dog, so it goes to a person whatever the model thinks.
4. Press **Run a day after the driver app update**. Drivers now write new codes, 53 of 60 notes go to the large model, and an "ALARM" appears.
5. Press **Add reviewed notes to training data**, train with **Train: distill and fine-tune**, press **Ship release**, and run the update day again. It reads "Within limits". **Roll back** returns the earlier release.

## What it does

| Part | What it does |
|---|---|
| Baseline and business outcome | Compares today's rules, the large model and the candidate on accuracy, cost and wrong routes per day |
| Training data | Counts raw notes, dropped copies, masked phone numbers and reviewed notes |
| Train and gate a release | Trains a candidate, lists the ten checks, and ships or rolls back |
| Route a driver note | Sends one typed note through the live release |
| Watch it in production | Plays a day of notes and lists the ones a reviewer should see |

## How the AI is kept honest

- **Exact copies of the test notes are kept out of training.** At the start, the 96 test notes also use other phrasings than the training notes. The buttons can change that: 14 of the 60 notes in **Run a normal day** use test phrasings, and **Add reviewed notes to training data** puts the ones under review into the next training. A copy with one letter changed is not caught.
- **Hard cases have their own checks.** Negation, driver shorthand and two problems in one note must each reach 80%. Each group has only six notes, and the reviewed notes contain similar cases.
- **Safety words send a note to a person.** A word list decides this before the model's answer counts. The list is short: "pitbull charged at me" slipped past it, and only low confidence held that note back.
- **Doubtful notes are not guessed.** Below 0.45 confidence, a note goes to the large model. If more than 30% go there in a day, the alarm shows. A confident wrong answer passes this check.
- **A blocked release cannot ship.** The server repeats the gate when you press the button. The final test day in step 5 replays the same notes that were just added to the training data, so it shows the loop works, not how well the model copes with new codes.

![The alarm after the driver app update, with the notes a reviewer should see](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-exception-distiller/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Invented notes] --> C[Clean: drop copies, mask phones]
  C --> L[Large model stand-in labels them]
  L --> D[Distill the small model]
  H[Reviewed notes] --> T[Fine-tune]
  D --> T --> G{Release gate}
  G -->|pass| V[Live release]
  V -->|safety word| P[Person]
  V -->|low confidence| L
  V --> M[Monitor] -->|corrections| H
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Small model | A linear softmax classifier written in NumPy |
| Screen | One HTML page with its script inside, no build step |
| Tests | pytest, with ruff as the linter |

## Run it

Needs Python 3.11 or newer. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn exceptions_model.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **No language model is called.** The stand-in answers from the true label with a fixed error rate. Its scores, price of $1.90 per 1,000 notes and 900 ms are assumptions.
- **Small model:** it reads words, word pairs and letter triples. It first learns from the stand-in's probabilities, then from 307 reviewed notes.
- **Release id:** a hash of the weights and the data settings. A test checks that training twice gives the same id.
- **State:** there is no database. Visitors share one state, and **Reset demo** or a restart clears it.
- **Tests:** they cover the data cleaning, both gate results, shipping, rollback, the safety path, the alarm and the API.
- **Not included:** sign-in, real driver notes, and a link to a dispatch system.
