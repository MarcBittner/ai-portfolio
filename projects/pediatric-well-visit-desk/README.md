# Pediatric well-visit desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pediatric-well-visit-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a child's check-up, someone has to work out which shots and screenings are due and
write to the family. This app reads a chart, lists what is due, drafts the note, and holds
it until the checks pass and a clinician ticks approval.

**Live demo: [pediatric-well-visit-desk.demo.tanglement.ai](https://pediatric-well-visit-desk.demo.tanglement.ai)**

All children are invented. The schedule is simplified and is not medical advice.

![The desk with one child's due list and the draft note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pediatric-well-visit-desk/docs/main.webp)

## Try it

1. Pick "Leo, 18 months". A HepB dose and two screenings are due, and the weight chart is flagged.
2. Press **Draft with live model**. You get a draft with its author named, or an error. A refused draft is shown with its reasons.
3. Press **Send to family** without ticking the box. The result is "blocked".
4. Add "MMR today, give 5 ml of syrup" to the note, tick **I am the clinician and I approve this note** and send. It is blocked for the vaccine and for the medicine dose.
5. Press **Use template draft**, tick the box again and send. The note goes to the demo outbox. No real message is sent.

## What it does

| Part | What it does |
|---|---|
| Today's patients | Picks one of the invented children and shows what the parent wrote |
| What is due, computed from the chart | Vaccines, screenings, a weight flag and a small growth chart |
| Note to the family | A model draft or a template, editable, with approval and send |
| Rules checked against hand-labelled charts | Found, missed and wrongly added items for the rules |

## How the AI is kept honest

- **Code decides what is due.** Ages in months, dose counts and minimum gaps between doses are plain rules in `rules.py`. The model is not asked what is due. Limit: the schedule covers seven vaccine series and four screenings, simplified, and knows only what the chart records.
- **A model draft is checked before you see it as the note.** Word patterns in `note.py` look for wrong vaccines, doses and claims, and a draft they catch is replaced by the template. Limit: patterns miss things, so read the note before you approve it.
- **Sending checks the text again.** The server runs the same checks on the edited note and also wants the approval flag. Limit: there is no login. The flag is a checkbox that the caller sets.
- **The rules are scored on the page.** Six charts carry hand-written expected results, and the table counts what was found, missed or wrongly added. Limit: six charts do not cover the whole schedule.

![A blocked send with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pediatric-well-visit-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules: due list]
  A --> N[Note: template and checks]
  N -->|chat request| G[Model endpoint, optional]
  A --> O[(Outbox in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file and a small JavaScript module, `ui.js` |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/pediatric-well-visit-desk
./run.sh setup
./run.sh test
./run.sh serve    # http://127.0.0.1:8045
```

To use a model, set `LLM_GATEWAY_URL` before you serve. The request sends no key and no model name. Without it the page uses the template.

## Technical details

- **Privacy:** the model request carries the child's name, the due vaccines and checks, whether weight needs follow-up and the parent's concern. It also carries a visitor id.
- **Outbox:** the last 50 sent notes stay in memory and are lost on restart. There is no database.
- **Model failures:** at the model's rate limit the page shows an error and you press **Use template draft**. A reply in an unexpected shape can fail the request.
- **Data:** the charts are written by hand in `data.py`.
- **Container:** `Dockerfile` serves on `$PORT`, with `GET /health`.
- **Not included:** user accounts, real messaging, a clinical schedule or an electronic record connection.
